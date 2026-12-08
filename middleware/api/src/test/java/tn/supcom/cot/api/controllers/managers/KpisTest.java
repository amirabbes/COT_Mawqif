package tn.supcom.cot.api.controllers.managers;

import org.junit.jupiter.api.Test;
import tn.supcom.cot.api.entities.Alert;
import tn.supcom.cot.api.entities.Visit;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class KpisTest {

    static final Instant FROM = Instant.parse("2026-12-08T00:00:00Z");
    static final Instant TO = Instant.parse("2026-12-09T00:00:00Z");

    static Visit visit(String status, String entry, String exit, Long seconds, Double amount) {
        var v = Visit.of("parking-1", "123 TUN 4567", entry == null ? null : Instant.parse(entry));
        v.setStatus(status);
        v.setExitAt(exit == null ? null : Instant.parse(exit));
        v.setDurationSeconds(seconds);
        v.setAmount(amount);
        return v;
    }

    static Alert alert(String type, String at) {
        var a = Alert.of("parking-1", type);
        a.setCreatedAt(Instant.parse(at));
        return a;
    }

    @Test
    void computesFlowsStayRotationRevenueAndIncidents() {
        var visits = List.of(
                visit(Visit.EXITED, "2026-12-08T08:00:00Z", "2026-12-08T09:00:00Z", 3600L, 2.0),
                visit(Visit.EXITED, "2026-12-08T10:00:00Z", "2026-12-08T13:00:00Z", 10800L, 6.0),
                visit(Visit.INSIDE, "2026-12-08T20:00:00Z", null, null, null),
                visit(Visit.REFUSED, "2026-12-08T21:00:00Z", null, null, null),
                // entré la veille, sorti dans la période : compte comme sortie, pas comme entrée
                visit(Visit.EXITED, "2026-12-07T22:00:00Z", "2026-12-08T01:00:00Z", 10800L, 6.0));
        var alerts = List.of(
                alert("plate_refused", "2026-12-08T21:00:00Z"),
                alert("unauthorized_access", "2026-12-08T22:00:00Z"),
                alert("plate_refused", "2026-12-08T23:00:00Z"),
                alert("plate_refused", "2026-12-07T23:00:00Z")); // hors période

        var k = Kpis.compute(visits, alerts, 10, FROM, TO);

        assertEquals(3, k.entries());
        assertEquals(1, k.refused());
        assertEquals(3, k.exits());
        assertEquals(8400L, k.averageStaySeconds());   // (3600 + 10800 + 10800) / 3
        assertEquals(0.3, k.rotation());               // 3 sorties / 10 places
        assertEquals(new BigDecimal("14.000"), k.revenue());
        assertEquals(Map.of("plate_refused", 2, "unauthorized_access", 1), k.incidents());
        assertEquals(3, k.incidentsTotal());
    }

    @Test
    void emptyPeriod() {
        var k = Kpis.compute(List.of(), List.of(), 10, FROM, TO);
        assertEquals(0, k.exits());
        assertNull(k.averageStaySeconds());
        assertEquals(0.0, k.rotation());
        assertEquals(new BigDecimal("0.000"), k.revenue());
    }
}
