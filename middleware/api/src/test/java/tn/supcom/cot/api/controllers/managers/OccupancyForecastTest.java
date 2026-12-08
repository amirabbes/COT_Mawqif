package tn.supcom.cot.api.controllers.managers;

import org.junit.jupiter.api.Test;
import tn.supcom.cot.api.entities.Visit;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OccupancyForecastTest {

    static final Instant NOW = Instant.parse("2026-12-08T10:00:00Z");

    static Visit stay(Instant entry, Instant exit) {
        var v = Visit.of("parking-1", "111 TUN 1111", entry);
        v.setStatus(exit == null ? Visit.INSIDE : Visit.EXITED);
        v.setExitAt(exit);
        return v;
    }

    @Test
    void rateCountsCarsInsideAtThatMoment() {
        var visits = List.of(
                stay(NOW.minusSeconds(3600), null),
                stay(NOW.minusSeconds(7200), NOW.minusSeconds(60)),
                stay(NOW.minusSeconds(7200), NOW.plusSeconds(60)));
        assertEquals(0.2, OccupancyForecast.rateAt(visits, 10, NOW));
        assertEquals(0.0, OccupancyForecast.rateAt(visits, 0, NOW));
    }

    @Test
    void refusedVisitsAndStaleCarsAreIgnored() {
        var refused = stay(NOW.minusSeconds(60), null);
        refused.setStatus(Visit.REFUSED);
        var stale = stay(NOW.minus(Duration.ofHours(30)), null);
        var r = OccupancyForecast.compute(List.of(refused, stale), 10, NOW, 24, 2);
        assertEquals(0.0, r.currentRate());
    }

    @Test
    void withoutHistoryTheCurrentRateIsCarriedForward() {
        var visits = List.of(stay(NOW.minusSeconds(600), null), stay(NOW.minusSeconds(300), null));
        var r = OccupancyForecast.compute(visits, 10, NOW, 24, 3);
        assertEquals(0.2, r.currentRate());
        assertEquals(3, r.forecast().size());
        r.forecast().forEach(p -> {
            assertEquals(OccupancyForecast.CURRENT, p.method());
            assertEquals(0.2, p.rate());
        });
    }

    @Test
    void usesTheSameHourOnPreviousDaysAndBlendsWithNow() {
        // Chaque jour, de 11 h à 12 h, 8 voitures sur 10. Maintenant (10 h) : 2 voitures.
        var visits = new ArrayList<Visit>();
        for (int day = 1; day <= 3; day++) {
            var start = Instant.parse("2026-12-08T11:00:00Z").minus(Duration.ofDays(day));
            for (int car = 0; car < 8; car++) visits.add(stay(start, start.plus(Duration.ofHours(1))));
        }
        visits.add(stay(NOW.minusSeconds(600), null));
        visits.add(stay(NOW.minusSeconds(300), null));

        var r = OccupancyForecast.compute(visits, 10, NOW, 24, 2);
        var next = r.forecast().get(0);                        // 11 h : 60 % actuel, 40 % historique
        assertEquals(Instant.parse("2026-12-08T11:00:00Z"), next.t());
        assertEquals(OccupancyForecast.SAME_HOUR_LAST_DAYS, next.method());
        assertEquals(3, next.samples());
        assertEquals(0.44, next.rate(), 1e-9);                 // 0.6 × 0.2 + 0.4 × 0.8
        var after = r.forecast().get(1);                       // 12 h : tous partis les jours précédents
        assertEquals(0.06, after.rate(), 1e-9);                // 0.3 × 0.2 + 0.7 × 0.0
    }

    @Test
    void historyStartsWithTheFirstData() {
        var visits = List.of(stay(NOW.minus(Duration.ofMinutes(90)), null));
        var r = OccupancyForecast.compute(visits, 10, NOW, 24, 1);
        assertEquals(3, r.history().size());                   // heures de 8 h (entrée à 8 h 30), 9 h et 10 h
        assertTrue(r.history().stream().allMatch(p -> OccupancyForecast.OBSERVED.equals(p.method())));
    }
}
