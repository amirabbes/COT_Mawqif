package tn.supcom.cot.api.controllers.managers;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;

/**
 * Règles d'accès et de tarification, sans base de données ni MQTT : testables seules (AccessRulesTest).
 * AccessManager rassemble la situation (liste noire, réservation, places...) puis appelle decide().
 */
public final class AccessRules {
    private AccessRules() {}

    /** Deux lectures de la même plaque à moins de 30 s : la caméra a vu deux fois la même voiture. */
    public static final Duration DUPLICATE_WINDOW = Duration.ofSeconds(30);
    /** Une voiture "à l'intérieur" depuis plus longtemps a sans doute manqué sa sortie : on ne la compte plus. */
    public static final Duration MAX_STAY = Duration.ofHours(24);
    /** Une réservation est honorée à partir de 15 min avant son début. */
    public static final Duration RESERVATION_GRACE = Duration.ofMinutes(15);

    /**
     * Au-delà, l'événement est arrivé en retard (coupure réseau, backend redémarré) : la voiture n'est plus devant la
     * barrière. Le passage est enregistré, mais on n'ouvre pas.
     */
    public static final Duration MAX_OPENING_DELAY = Duration.ofMinutes(2);

    public enum Outcome { ACCEPTED, REFUSED, IGNORED }

    /** Ce que le backend sait au moment où la plaque est lue à l'entrée. */
    public record Situation(
            boolean validPlate,
            boolean duplicateRead,
            boolean blacklisted,
            boolean alreadyInside,
            boolean hasReservation,
            /** Places libres selon les capteurs et les passages en cours (le plus petit des deux). */
            int freeSlots,
            /** Réservations en cours dont la voiture n'est pas encore entrée : places à garder. */
            int pendingReservations,
            /** Vrai : une place libre ne suffit pas, il faut une réservation (mawqif.access.reservation-required). */
            boolean reservationRequired) {}

    /**
     * Résultat. {@code code} est enregistré dans le passage ; {@code alertType} est l'alerte à lever (ou null).
     */
    public record Decision(Outcome outcome, String code, String alertType, String message) {
        public boolean accepted() { return outcome == Outcome.ACCEPTED; }
    }

    public static Decision decide(Situation s) {
        if (!s.validPlate()) {
            return new Decision(Outcome.REFUSED, "invalid_plate", "plate_refused", "Plaque illisible");
        }
        if (s.duplicateRead()) {
            return new Decision(Outcome.IGNORED, "duplicate_read", null, "Lecture en double ignorée");
        }
        if (s.blacklisted()) {
            return new Decision(Outcome.REFUSED, "blacklisted", "unauthorized_access", "Plaque sur liste noire");
        }
        if (s.alreadyInside()) {
            return new Decision(Outcome.REFUSED, "already_inside", "unauthorized_access",
                    "Plaque déjà à l'intérieur (plaque clonée ou sortie non vue)");
        }
        if (s.hasReservation()) {
            return new Decision(Outcome.ACCEPTED, "reservation", null, "Entrée sur réservation");
        }
        if (s.reservationRequired()) {
            return new Decision(Outcome.REFUSED, "no_reservation", "plate_refused", "Pas de réservation à cette heure");
        }
        if (s.freeSlots() - s.pendingReservations() > 0) {
            return new Decision(Outcome.ACCEPTED, "free_slot", null, "Place disponible");
        }
        var message = s.freeSlots() > 0 ? "Places restantes réservées" : "Parking complet";
        return new Decision(Outcome.REFUSED, "parking_full", "plate_refused", message);
    }

    /** La voiture vue à {@code eventAt} est-elle encore devant la barrière ? */
    public static boolean mayOpen(Instant eventAt, Instant now) {
        return Duration.between(eventAt, now).compareTo(MAX_OPENING_DELAY) <= 0;
    }

    /**
     * Montant à payer : gratuit pendant {@code freePeriod}, puis chaque heure commencée est due.
     * Arrondi au millime (3 décimales, comme le dinar).
     */
    public static BigDecimal fee(Duration stay, BigDecimal hourlyRate, Duration freePeriod) {
        if (stay.isNegative() || stay.compareTo(freePeriod) <= 0) return BigDecimal.ZERO.setScale(3);
        long seconds = stay.toSeconds();
        long hours = (seconds + 3599) / 3600;
        return hourlyRate.multiply(BigDecimal.valueOf(hours)).setScale(3, RoundingMode.HALF_UP);
    }
}
