package tn.supcom.cot.api.controllers.managers;

import jakarta.enterprise.context.ApplicationScoped;
import jakarta.enterprise.inject.Instance;
import jakarta.inject.Inject;
import jakarta.persistence.EntityNotFoundException;
import jakarta.ws.rs.BadRequestException;
import org.eclipse.microprofile.config.ConfigProvider;
import tn.supcom.cot.api.boundaries.Dtos.VisitDto;
import tn.supcom.cot.api.controllers.managers.AccessRules.Outcome;
import tn.supcom.cot.api.controllers.managers.AccessRules.Situation;
import tn.supcom.cot.api.controllers.repositories.BlacklistRepository;
import tn.supcom.cot.api.controllers.repositories.VisitRepository;
import tn.supcom.cot.api.entities.Parking;
import tn.supcom.cot.api.entities.Reservation;
import tn.supcom.cot.api.entities.Visit;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Comparator;
import java.util.List;
import java.util.logging.Level;
import java.util.logging.Logger;

/**
 * Décision d'accès automatique (événements vehicle_entered / vehicle_exited du contrat MQTT).
 *
 * Entrée : plaque lue → situation (liste noire, réservation, places) → AccessRules.decide →
 * commande signée d'ouverture, ou refus avec alerte. Chaque décision est enregistrée dans "visits".
 * Sortie : le passage en cours est fermé (durée, montant) et la barrière s'ouvre.
 *
 * Seul le backend décide : ni la passerelle ni l'IA n'ouvrent la barrière.
 * Méthodes synchronisées : valable pour une seule instance du backend (comme ReservationManager).
 */
@ApplicationScoped
public class AccessManager {
    private static final Logger LOG = Logger.getLogger(AccessManager.class.getName());

    private final BigDecimal hourlyRate = ConfigProvider.getConfig()
            .getOptionalValue("mawqif.tariff.hourly-rate", BigDecimal.class).orElse(new BigDecimal("2.000"));
    private final Duration freePeriod = Duration.ofMinutes(ConfigProvider.getConfig()
            .getOptionalValue("mawqif.tariff.free-minutes", Integer.class).orElse(15));

    private final boolean reservationRequired = ConfigProvider.getConfig()
            .getOptionalValue("mawqif.access.reservation-required", Boolean.class).orElse(true);

    @Inject
    private VisitRepository visitRepository;
    @Inject
    private BlacklistRepository blacklistRepository;
    @Inject
    private ParkingManager parkingManager;
    @Inject
    private ReservationManager reservationManager;
    // Instance<> : évite le cycle MqttManager -> ThingManager -> AccessManager -> CommandManager -> MqttManager.
    @Inject
    private Instance<CommandManager> commandManager;
    @Inject
    private AlertManager alertManager;
    @Inject
    private WebSocketManager webSocketManager;

    /** Message datum "vehicle_entered" : {"parking", "plate", "ts"}. */
    public synchronized void onVehicleEntered(String parkingId, String rawPlate, String ts) {
        var at = parseTs(ts);
        var parking = findParking(parkingId);
        if (parking == null) return;

        var plate = normalizeOrNull(rawPlate);
        if (plate == null) {
            var visit = Visit.of(parkingId, rawPlate == null ? "?" : rawPlate, at);
            refuse(visit, AccessRules.decide(new Situation(false, false, false, false, false, 0, 0, reservationRequired)));
            return;
        }

        var inside = visitRepository.findInside(parkingId).stream()
                .filter(v -> v.getEntryAt() != null && v.getEntryAt().isAfter(at.minus(AccessRules.MAX_STAY)))
                .toList();
        var latest = visitRepository.findLatest(parkingId, plate);
        boolean duplicate = latest.isPresent() && latest.get().getEntryAt() != null
                && Duration.between(latest.get().getEntryAt(), at).abs().compareTo(AccessRules.DUPLICATE_WINDOW) < 0;
        boolean alreadyInside = inside.stream().anyMatch(v -> plate.equals(v.getPlate()));

        var reservations = reservationManager.activeAt(parkingId, at, AccessRules.RESERVATION_GRACE);
        var mine = reservations.stream().filter(r -> plate.equals(r.getPlate()))
                .min(Comparator.comparing(Reservation::getFrom));
        int pending = (int) reservations.stream().filter(r -> !plate.equals(r.getPlate())).count();
        int free = Math.max(0, Math.min(parking.getFreeSlots(), parking.getTotalSlots() - inside.size()));

        var decision = AccessRules.decide(new Situation(true, duplicate,
                blacklistRepository.findById(plate).isPresent(), alreadyInside, mine.isPresent(), free, pending,
                reservationRequired));

        if (decision.outcome() == Outcome.IGNORED) {
            LOG.fine("vehicle_entered ignoré (" + decision.code() + ") : " + plate);
            return;
        }
        var visit = Visit.of(parkingId, plate, at);
        if (!decision.accepted()) {
            refuse(visit, decision);
            return;
        }
        visit.setStatus(Visit.INSIDE);
        visit.setDecision(decision.code());
        visit.setMessage(decision.message());
        mine.ifPresent(r -> {
            visit.setReservationId(r.getId());
            reservationManager.markUsed(r);
        });
        visitRepository.save(visit);
        webSocketManager.broadcast("visit_updated", VisitDto.from(visit), WebSocketManager.ADMIN);
        openBarrier(parkingId, "entrée automatique : " + plate, at);
    }

    /** Message datum "vehicle_exited" : ferme le passage en cours, calcule durée et montant, ouvre la barrière. */
    public synchronized void onVehicleExited(String parkingId, String rawPlate, String ts) {
        var at = parseTs(ts);
        if (findParking(parkingId) == null) return;
        var plate = normalizeOrNull(rawPlate);
        if (plate == null) {
            LOG.warning("vehicle_exited : plaque illisible (" + rawPlate + "), barrière ouverte quand même");
            openBarrier(parkingId, "sortie : plaque illisible", at);
            return;
        }

        var visit = visitRepository.findInside(parkingId).stream()
                .filter(v -> plate.equals(v.getPlate()))
                .max(Comparator.comparing(Visit::getEntryAt, Comparator.nullsFirst(Comparator.naturalOrder())))
                .map(Versions::bump)
                .orElse(null);
        if (visit == null) {
            // Entrée jamais vue (backend redémarré, entrée manuelle...) : on trace la sortie sans durée.
            visit = Visit.of(parkingId, plate, null);
            visit.setDecision("exit_without_entry");
            visit.setMessage("Sortie sans entrée enregistrée");
        } else if (visit.getEntryAt() != null) {
            var stay = Duration.between(visit.getEntryAt(), at);
            if (stay.isNegative()) stay = Duration.ZERO;
            visit.setDurationSeconds(stay.toSeconds());
            visit.setAmount(AccessRules.fee(stay, hourlyRate, freePeriod).doubleValue());
        }
        visit.setStatus(Visit.EXITED);
        visit.setExitAt(at);
        visitRepository.save(visit);
        webSocketManager.broadcast("visit_updated", VisitDto.from(visit), WebSocketManager.ADMIN);
        // On ne retient jamais une voiture à l'intérieur : la sortie est toujours ouverte (sauf message en retard).
        openBarrier(parkingId, "sortie : " + plate, at);
    }

    public List<Visit> list(String parkingId, String status, String plate, int limit) {
        var normalized = plate == null || plate.isBlank() ? null : ReservationManager.normalizePlate(plate);
        return visitRepository.search(parkingId, status, normalized, Math.max(1, Math.min(limit, 200)));
    }

    private void refuse(Visit visit, AccessRules.Decision decision) {
        visit.setStatus(Visit.REFUSED);
        visit.setDecision(decision.code());
        visit.setMessage(decision.message());
        visitRepository.save(visit);
        webSocketManager.broadcast("visit_updated", VisitDto.from(visit), WebSocketManager.ADMIN);
        if (decision.alertType() != null) {
            alertManager.raise(visit.getParkingId(), decision.alertType(), null, visit.getPlate(), decision.message());
        }
    }

    private void openBarrier(String parkingId, String reason, Instant eventAt) {
        if (!AccessRules.mayOpen(eventAt, Instant.now())) {
            LOG.warning("Barrière non ouverte, événement reçu en retard (" + eventAt + ") : " + reason);
            return;
        }
        try {
            commandManager.get().openBarrier(parkingId, reason);
        } catch (Exception e) {
            LOG.log(Level.SEVERE, "Ouverture automatique impossible (" + reason + ")", e);
        }
    }

    private Parking findParking(String parkingId) {
        try {
            return parkingManager.find(parkingId);
        } catch (EntityNotFoundException e) {
            LOG.warning("Événement d'accès pour un parking inconnu ignoré : " + parkingId);
            return null;
        }
    }

    private static String normalizeOrNull(String plate) {
        try {
            return ReservationManager.normalizePlate(plate);
        } catch (BadRequestException e) {
            return null;
        }
    }

    /** Heure de l'événement donnée par la caméra ; heure du serveur si absente ou illisible. */
    private static Instant parseTs(String ts) {
        if (ts == null) return Instant.now();
        try {
            return Instant.parse(ts);
        } catch (DateTimeParseException e) {
            return Instant.now();
        }
    }
}
