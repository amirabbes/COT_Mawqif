package tn.supcom.cot.api.controllers.managers;

import tn.supcom.cot.api.entities.Alert;
import tn.supcom.cot.api.entities.Visit;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import java.util.TreeMap;

/**
 * Indicateurs d'un parking sur une période [from, to), calculés à partir du journal des passages et des alertes.
 * Sans base de données : testé seul (KpisTest).
 *
 * @param entries            entrées acceptées pendant la période
 * @param refused            entrées refusées pendant la période
 * @param exits              sorties pendant la période
 * @param averageStaySeconds durée moyenne des stationnements terminés pendant la période (null si aucun)
 * @param rotation           sorties par place : nombre moyen de voitures qui se sont succédé sur une place
 * @param revenue            recettes en dinars (TND) des sorties de la période
 * @param incidents          nombre d'alertes par type
 */
public record Kpis(Instant from, Instant to, int entries, int refused, int exits, Long averageStaySeconds,
                   double rotation, BigDecimal revenue, Map<String, Integer> incidents) {

    public int incidentsTotal() {
        return incidents.values().stream().mapToInt(Integer::intValue).sum();
    }

    public static Kpis compute(Collection<Visit> visits, Collection<Alert> alerts, int totalSlots, Instant from, Instant to) {
        int entries = 0, refused = 0, exits = 0;
        long staySum = 0;
        int stays = 0;
        var revenue = BigDecimal.ZERO;
        for (var v : visits) {
            if (in(v.getEntryAt(), from, to)) {
                if (Visit.REFUSED.equals(v.getStatus())) refused++;
                else entries++;
            }
            if (Visit.EXITED.equals(v.getStatus()) && in(v.getExitAt(), from, to)) {
                exits++;
                if (v.getDurationSeconds() != null) {
                    staySum += v.getDurationSeconds();
                    stays++;
                }
                if (v.getAmount() != null) revenue = revenue.add(BigDecimal.valueOf(v.getAmount()));
            }
        }
        var incidents = new TreeMap<String, Integer>();
        for (var a : alerts) {
            if (in(a.getCreatedAt(), from, to)) incidents.merge(a.getType(), 1, Integer::sum);
        }
        double rotation = totalSlots > 0 ? Math.round(exits * 100.0 / totalSlots) / 100.0 : 0;
        return new Kpis(from, to, entries, refused, exits, stays == 0 ? null : staySum / stays, rotation,
                revenue.setScale(3, RoundingMode.HALF_UP), incidents);
    }

    private static boolean in(Instant t, Instant from, Instant to) {
        return t != null && !t.isBefore(from) && t.isBefore(to);
    }
}
