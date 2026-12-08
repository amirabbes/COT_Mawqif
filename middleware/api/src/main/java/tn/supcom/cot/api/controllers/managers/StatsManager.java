package tn.supcom.cot.api.controllers.managers;

import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import tn.supcom.cot.api.controllers.repositories.AlertRepository;
import tn.supcom.cot.api.controllers.repositories.VisitRepository;

import java.time.Duration;
import java.time.Instant;

/** KPI et prévision d'occupation d'un parking (lecture seule : rien n'est enregistré). */
@ApplicationScoped
public class StatsManager {

    @Inject
    private ParkingManager parkingManager;
    @Inject
    private VisitRepository visitRepository;
    @Inject
    private AlertRepository alertRepository;

    /** Indicateurs des {@code hours} dernières heures (1 à 720, soit 30 jours). */
    public Kpis kpis(String parkingId, int hours) {
        var parking = parkingManager.find(parkingId); // 404 si inconnu
        var to = Instant.now();
        var from = to.minus(Duration.ofHours(Math.max(1, Math.min(hours, 720))));
        return Kpis.compute(visitRepository.findActiveSince(parkingId, from),
                alertRepository.findByParkingSince(parkingId, from), parking.getTotalSlots(), from, to);
    }

    /** Occupation des 24 dernières heures et prévision pour les {@code hours} prochaines (1 à 12). */
    public OccupancyForecast.Result forecast(String parkingId, int hours) {
        var parking = parkingManager.find(parkingId);
        var now = Instant.now();
        var visits = visitRepository.findActiveSince(parkingId, now.minus(OccupancyForecast.LOOKBACK));
        return OccupancyForecast.compute(visits, parking.getTotalSlots(), now, 24, Math.max(1, Math.min(hours, 12)));
    }
}
