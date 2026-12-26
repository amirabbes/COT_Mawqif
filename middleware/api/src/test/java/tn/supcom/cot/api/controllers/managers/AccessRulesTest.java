package tn.supcom.cot.api.controllers.managers;

import org.junit.jupiter.api.Test;
import tn.supcom.cot.api.controllers.managers.AccessRules.Outcome;
import tn.supcom.cot.api.controllers.managers.AccessRules.Situation;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AccessRulesTest {

    /** Plaque valide, pas de doublon, pas sur liste noire, pas déjà dedans, sans réservation. */
    private static Situation normal(int free, int pending) {
        return new Situation(true, false, false, false, false, free, pending, false);
    }

    @Test
    void acceptsWhenASlotIsFree() {
        var d = AccessRules.decide(normal(3, 0));
        assertEquals(Outcome.ACCEPTED, d.outcome());
        assertEquals("free_slot", d.code());
        assertNull(d.alertType());
    }

    @Test
    void refusesWhenFull() {
        var d = AccessRules.decide(normal(0, 0));
        assertEquals(Outcome.REFUSED, d.outcome());
        assertEquals("parking_full", d.code());
        assertEquals("plate_refused", d.alertType());
    }

    @Test
    void keepsSlotsForPendingReservations() {
        var d = AccessRules.decide(normal(2, 2));
        assertEquals(Outcome.REFUSED, d.outcome());
        assertEquals("Places restantes réservées", d.message());
        assertEquals(Outcome.ACCEPTED, AccessRules.decide(normal(3, 2)).outcome());
    }

    @Test
    void reservationGetsInEvenWhenFull() {
        var d = AccessRules.decide(new Situation(true, false, false, false, true, 0, 5, false));
        assertEquals(Outcome.ACCEPTED, d.outcome());
        assertEquals("reservation", d.code());
    }

    @Test
    void withoutReservationIsRefusedWhenRequired() {
        var d = AccessRules.decide(new Situation(true, false, false, false, false, 5, 0, true));
        assertEquals(Outcome.REFUSED, d.outcome());
        assertEquals("no_reservation", d.code());
        assertEquals("reservation", AccessRules.decide(new Situation(true, false, false, false, true, 5, 0, true)).code());
    }

    @Test
    void platesAreWrittenLikeTheCameraReadsThem() {
        for (var typed : new String[]{"123 TUN 4567", "123TUN4567", " 123-tun-4567 "}) {
            assertEquals("123 TUN 4567", ReservationManager.normalizePlate(typed));
        }
        assertEquals("RS 12345", ReservationManager.normalizePlate("rs 12345"));
    }

    @Test
    void blacklistWinsOverReservation() {
        var d = AccessRules.decide(new Situation(true, false, true, false, true, 5, 0, false));
        assertEquals(Outcome.REFUSED, d.outcome());
        assertEquals("blacklisted", d.code());
        assertEquals("unauthorized_access", d.alertType());
    }

    @Test
    void plateAlreadyInsideIsSuspicious() {
        var d = AccessRules.decide(new Situation(true, false, false, true, false, 5, 0, false));
        assertEquals(Outcome.REFUSED, d.outcome());
        assertEquals("unauthorized_access", d.alertType());
    }

    @Test
    void duplicateReadIsIgnoredWithoutAlert() {
        var d = AccessRules.decide(new Situation(true, true, true, true, false, 0, 0, false));
        assertEquals(Outcome.IGNORED, d.outcome());
        assertNull(d.alertType());
    }

    @Test
    void unreadablePlateIsRefused() {
        var d = AccessRules.decide(new Situation(false, false, false, false, false, 5, 0, false));
        assertEquals(Outcome.REFUSED, d.outcome());
        assertEquals("invalid_plate", d.code());
    }

    @Test
    void lateEventDoesNotOpenBarrier() {
        var now = Instant.parse("2026-12-25T10:00:00Z");
        assertTrue(AccessRules.mayOpen(now.minusSeconds(5), now));
        assertTrue(AccessRules.mayOpen(now.plusSeconds(5), now)); // horloge de la caméra un peu en avance
        assertFalse(AccessRules.mayOpen(now.minusSeconds(600), now));
    }

    @Test
    void feeIsFreeDuringGracePeriod() {
        var rate = new BigDecimal("2.000");
        var free = Duration.ofMinutes(15);
        assertEquals(new BigDecimal("0.000"), AccessRules.fee(Duration.ofMinutes(15), rate, free));
        assertEquals(new BigDecimal("0.000"), AccessRules.fee(Duration.ofSeconds(-5), rate, free));
    }

    @Test
    void feeChargesEveryStartedHour() {
        var rate = new BigDecimal("2.000");
        var free = Duration.ofMinutes(15);
        assertEquals(new BigDecimal("2.000"), AccessRules.fee(Duration.ofMinutes(16), rate, free));
        assertEquals(new BigDecimal("2.000"), AccessRules.fee(Duration.ofHours(1), rate, free));
        assertEquals(new BigDecimal("4.000"), AccessRules.fee(Duration.ofMinutes(61), rate, free));
        assertEquals(new BigDecimal("1.750"), AccessRules.fee(Duration.ofMinutes(30), new BigDecimal("1.750"), free));
    }
}
