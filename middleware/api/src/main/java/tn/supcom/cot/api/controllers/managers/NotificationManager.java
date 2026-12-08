package tn.supcom.cot.api.controllers.managers;

import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.persistence.EntityNotFoundException;
import jakarta.ws.rs.BadRequestException;
import tn.supcom.cot.api.controllers.repositories.NotificationRepository;
import tn.supcom.cot.api.controllers.repositories.ReservationRepository;
import tn.supcom.cot.api.entities.Alert;
import tn.supcom.cot.api.entities.Notification;
import tn.supcom.cot.api.entities.Reservation;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/**
 * Notifie l'automobiliste concerné par une alerte : celui qui a une réservation pour cette plaque dans ce parking,
 * en cours ou récente (de 15 minutes avant son début à 24 heures après sa fin). Les autres alertes (parking complet,
 * objet hors ligne) ne concernent que l'exploitant.
 */
@ApplicationScoped
public class NotificationManager {
    static final Set<String> TYPES = Set.of("wrong_parking", "plate_refused", "unauthorized_access");
    private static final Duration BEFORE = AccessRules.RESERVATION_GRACE;
    private static final Duration AFTER = Duration.ofHours(24);

    @Inject
    private NotificationRepository repository;
    @Inject
    private ReservationRepository reservations;
    @Inject
    private WebSocketManager webSocketManager;

    /** Crée une notification par automobiliste concerné (souvent zéro ou un). */
    public List<Notification> onAlert(Alert alert) {
        if (!TYPES.contains(alert.getType()) || alert.getPlate() == null) return List.of();
        String plate;
        try {
            plate = ReservationManager.normalizePlate(alert.getPlate());
        } catch (BadRequestException e) {
            return List.of();
        }
        var at = alert.getCreatedAt() == null ? Instant.now() : alert.getCreatedAt();
        var owners = reservations.findByParking(alert.getParkingId()).stream()
                .filter(r -> plate.equals(r.getPlate()))
                .filter(r -> Reservation.ACTIVE.equals(r.getStatus()) || Reservation.USED.equals(r.getStatus()))
                .filter(r -> !at.isBefore(r.getFrom().minus(BEFORE)) && at.isBefore(r.getTo().plus(AFTER)))
                .map(Reservation::getOwnerId).filter(Objects::nonNull).distinct().toList();
        var texts = texts(alert);
        return owners.stream().map(owner -> {
            var n = repository.save(Notification.of(owner, alert, texts[0], texts[1]));
            // Signal seulement : chaque PWA recharge ses propres notifications (aucun contenu diffusé à tous).
            webSocketManager.broadcast("notification_created", Map.of("ownerId", owner), WebSocketManager.DRIVER);
            return n;
        }).toList();
    }

    /** Titre et message, en clair pour l'automobiliste. */
    static String[] texts(Alert alert) {
        var plate = alert.getPlate();
        var reason = alert.getMessage() == null || alert.getMessage().isBlank() ? null : alert.getMessage();
        return switch (alert.getType()) {
            case "wrong_parking" -> new String[]{"Stationnement à corriger",
                    "Votre véhicule " + plate + " est signalé mal garé"
                            + (alert.getSlot() != null ? " sur la place " + alert.getSlot() : "")
                            + (reason != null ? " (" + reason + ")" : "")
                            + ". Merci de le garer dans les limites d'une seule place."
                            + (alert.getEvidenceSha256() != null ? " Une photo horodatée a été enregistrée." : "")};
            case "plate_refused" -> new String[]{"Entrée refusée",
                    "L'entrée du véhicule " + plate + " a été refusée" + (reason != null ? " : " + reason : "") + "."};
            default -> new String[]{"Accès refusé pour votre plaque",
                    "Une tentative d'entrée avec la plaque " + plate + " a été refusée"
                            + (reason != null ? " : " + reason : "")
                            + ". Si ce n'était pas vous, contactez l'exploitant du parking."};
        };
    }

    public List<Notification> list(String ownerId, int limit) {
        return repository.findByOwner(ownerId, Math.max(1, Math.min(limit, 100)));
    }

    /** Notification de l'appelant (404 sinon, même si elle existe pour un autre compte). */
    public Notification get(String ownerId, String id) {
        return repository.findById(id).filter(n -> n.getOwnerId().equals(ownerId))
                .orElseThrow(() -> new EntityNotFoundException("Notification introuvable : " + id));
    }

    public Notification markRead(String ownerId, String id) {
        var n = get(ownerId, id);
        if (n.getReadAt() == null) {
            n.setReadAt(Instant.now());
            repository.save(Versions.bump(n));
        }
        return n;
    }
}
