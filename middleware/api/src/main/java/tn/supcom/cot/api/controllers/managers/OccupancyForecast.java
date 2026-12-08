package tn.supcom.cot.api.controllers.managers;

import tn.supcom.cot.api.entities.Visit;

import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

/**
 * Occupation passée (reconstituée à partir des passages) et prévision pour les prochaines heures.
 *
 * Occupation à l'instant t : voitures entrées avant t et pas encore sorties, divisé par le nombre de places.
 * Prévision de l'heure H (méthode « saisonnière naïve », simple à expliquer) :
 *  1. moyenne de l'occupation à la même heure les semaines précédentes (jusqu'à 4) ;
 *  2. sinon, à la même heure les jours précédents (jusqu'à 6) ;
 *  3. mélangée avec l'occupation actuelle : poids 60 % pour l'heure suivante, puis divisé par 2 à chaque heure ;
 *  4. sans historique, l'occupation actuelle est reconduite.
 * Sans base de données : testé seul (OccupancyForecastTest).
 */
public final class OccupancyForecast {
    private OccupancyForecast() {}

    public static final String SAME_HOUR_LAST_WEEKS = "same_hour_last_weeks";
    public static final String SAME_HOUR_LAST_DAYS = "same_hour_last_days";
    public static final String CURRENT = "current";
    public static final String OBSERVED = "observed";

    /** Historique nécessaire pour la méthode des semaines précédentes. */
    public static final Duration LOOKBACK = Duration.ofDays(29);
    private static final int MAX_WEEKS = 4;
    private static final int MAX_DAYS = 6;
    /** Relevés par heure pour calculer une moyenne horaire. */
    private static final int SAMPLES_PER_HOUR = 4;

    /**
     * @param t       début de l'heure
     * @param rate    taux d'occupation entre 0 et 1
     * @param method  OBSERVED pour l'historique, sinon la méthode de prévision utilisée
     * @param samples nombre d'heures passées utilisées pour la prévision (0 pour l'historique)
     */
    public record Point(Instant t, double rate, String method, int samples) {}

    public record Result(double currentRate, List<Point> history, List<Point> forecast) {}

    public static Result compute(Collection<Visit> visits, int totalSlots, Instant now, int historyHours, int forecastHours) {
        var counted = visits.stream()
                .filter(v -> !Visit.REFUSED.equals(v.getStatus()) && v.getEntryAt() != null)
                .toList();
        var dataStart = counted.stream().map(Visit::getEntryAt).min(Instant::compareTo).orElse(null);
        var hour = now.truncatedTo(ChronoUnit.HOURS);
        double current = rateAt(counted, totalSlots, now);

        var history = new ArrayList<Point>();
        for (int k = historyHours - 1; k >= 0; k--) {
            var start = hour.minus(Duration.ofHours(k));
            if (dataStart == null || start.plus(Duration.ofHours(1)).isBefore(dataStart)) continue;
            history.add(new Point(start, round(hourAverage(counted, totalSlots, start, now)), OBSERVED, 0));
        }

        var forecast = new ArrayList<Point>();
        for (int k = 1; k <= forecastHours; k++) {
            var target = hour.plus(Duration.ofHours(k));
            var seasonal = seasonal(counted, totalSlots, target, now, dataStart, Duration.ofDays(7), MAX_WEEKS, SAME_HOUR_LAST_WEEKS);
            if (seasonal == null) {
                seasonal = seasonal(counted, totalSlots, target, now, dataStart, Duration.ofDays(1), MAX_DAYS, SAME_HOUR_LAST_DAYS);
            }
            if (seasonal == null) {
                forecast.add(new Point(target, round(current), CURRENT, 0));
            } else {
                double w = 0.6 * Math.pow(0.5, k - 1);
                forecast.add(new Point(target, round(w * current + (1 - w) * seasonal.rate()), seasonal.method(), seasonal.samples()));
            }
        }
        return new Result(round(current), history, forecast);
    }

    /** Moyenne de la même heure, {@code step} plus tôt, sur au plus {@code max} périodes complètes et couvertes par les données. */
    private static Point seasonal(List<Visit> visits, int total, Instant target, Instant now, Instant dataStart,
                                  Duration step, int max, String method) {
        if (dataStart == null) return null;
        double sum = 0;
        int n = 0;
        for (int i = 1; i <= max; i++) {
            var start = target.minus(step.multipliedBy(i));
            var end = start.plus(Duration.ofHours(1));
            if (end.isAfter(now) || start.isBefore(dataStart)) continue;
            sum += hourAverage(visits, total, start, now);
            n++;
        }
        return n == 0 ? null : new Point(target, sum / n, method, n);
    }

    /** Moyenne de quelques relevés répartis dans l'heure (seulement ceux déjà passés). */
    static double hourAverage(List<Visit> visits, int total, Instant start, Instant now) {
        var step = Duration.ofHours(1).dividedBy(SAMPLES_PER_HOUR);
        double sum = 0;
        int n = 0;
        for (int i = 0; i < SAMPLES_PER_HOUR; i++) {
            var t = start.plus(step.multipliedBy(i)).plus(step.dividedBy(2));
            if (t.isAfter(now)) break;
            sum += rateAt(visits, total, t);
            n++;
        }
        return n == 0 ? rateAt(visits, total, now) : sum / n;
    }

    /** Taux d'occupation à l'instant t (les passages restés « à l'intérieur » plus de 24 h ne comptent plus). */
    static double rateAt(List<Visit> visits, int total, Instant t) {
        if (total <= 0) return 0;
        long inside = visits.stream()
                .filter(v -> !v.getEntryAt().isAfter(t))
                .filter(v -> v.getExitAt() == null ? Duration.between(v.getEntryAt(), t).compareTo(AccessRules.MAX_STAY) < 0
                        : v.getExitAt().isAfter(t))
                .count();
        return Math.min(1.0, (double) inside / total);
    }

    private static double round(double rate) {
        return Math.round(rate * 1000) / 1000.0;
    }
}
