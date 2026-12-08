package tn.supcom.cot.api.boundaries;

import tn.supcom.cot.api.entities.Alert;
import tn.supcom.cot.api.entities.Notification;
import tn.supcom.cot.api.entities.BarrierCommand;
import tn.supcom.cot.api.entities.BlacklistEntry;
import tn.supcom.cot.api.entities.Parking;
import tn.supcom.cot.api.entities.ParkingSlot;
import tn.supcom.cot.api.entities.Thing;
import tn.supcom.cot.api.entities.Visit;

import tn.supcom.cot.api.controllers.managers.Kpis;
import tn.supcom.cot.api.controllers.managers.OccupancyForecast;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;

/**
 * Objets échangés par l'API REST et le WebSocket.
 * Ils reprennent exactement les schémas de docs/contracts/openapi.yaml.
 */
public final class Dtos {
    private Dtos() {}

    public record ParkingDto(String id, String name, Double lat, Double lon, int totalSlots,
                             int freeSlots, String barrierState, Instant updatedAt) {
        public static ParkingDto from(Parking p) {
            return new ParkingDto(p.getId(), p.getName(), p.getLat(), p.getLon(), p.getTotalSlots(),
                    p.getFreeSlots(), p.getBarrierState(), p.getUpdatedAt());
        }
    }

    public record SlotDto(String id, String parkingId, int number, String state, String plate, Instant updatedAt) {
        public static SlotDto from(ParkingSlot s) {
            return new SlotDto(s.getId(), s.getParkingId(), s.getNumber(), s.getState(), s.getPlate(), s.getUpdatedAt());
        }
    }

    public record ThingDto(String id, String type, String parkingId, String state, Instant lastSeen, String lastDatum) {
        public static ThingDto from(Thing t) {
            return new ThingDto(t.getId(), t.getType(), t.getParkingId(), t.getState(), t.getLastSeen(), t.getLastDatum());
        }
    }

    /** evidenceSha256 : empreinte de la photo (GET /alerts/{id}/evidence), null si l'alerte n'en a pas. */
    public record AlertDto(String id, String parkingId, String type, String status, Integer slot, String plate,
                           String message, Instant createdAt, Instant acknowledgedAt, String evidenceSha256,
                           Instant evidenceCapturedAt) {
        public static AlertDto from(Alert a) {
            return new AlertDto(a.getId(), a.getParkingId(), a.getType(), a.getStatus(), a.getSlot(), a.getPlate(),
                    a.getMessage(), a.getCreatedAt(), a.getAcknowledgedAt(), a.getEvidenceSha256(),
                    a.getEvidenceCapturedAt());
        }
    }

    public record NotificationDto(String id, String alertId, String parkingId, String type, String title, String message,
                                  String plate, Integer slot, boolean evidence, Instant createdAt, Instant readAt) {
        public static NotificationDto from(Notification n) {
            return new NotificationDto(n.getId(), n.getAlertId(), n.getParkingId(), n.getType(), n.getTitle(),
                    n.getMessage(), n.getPlate(), n.getSlot(), n.isEvidence(), n.getCreatedAt(), n.getReadAt());
        }
    }

    public record CommandDto(String id, String thingId, String command, String status, Instant issuedAt, Instant expiresAt) {
        public static CommandDto from(BarrierCommand c) {
            return new CommandDto(c.getId(), c.getThingId(), c.getCommand(), c.getStatus(), c.getIssuedAt(), c.getExpiresAt());
        }
    }

    public record VisitDto(String id, String parkingId, String plate, String status, String decision, String message,
                           String reservationId, Instant entryAt, Instant exitAt, Long durationSeconds, Double amount) {
        public static VisitDto from(Visit v) {
            return new VisitDto(v.getId(), v.getParkingId(), v.getPlate(), v.getStatus(), v.getDecision(), v.getMessage(),
                    v.getReservationId(), v.getEntryAt(), v.getExitAt(), v.getDurationSeconds(), v.getAmount());
        }
    }

    public record BlacklistEntryDto(String plate, String reason, String addedBy, Instant createdAt) {
        public static BlacklistEntryDto from(BlacklistEntry e) {
            return new BlacklistEntryDto(e.getPlate(), e.getReason(), e.getAddedBy(), e.getCreatedAt());
        }
    }

    public record AddBlacklistRequest(String plate, String reason) {}

    /** KPI d'un parking (GET /parkings/{id}/stats). Montants en dinars (TND). */
    public record StatsDto(String parkingId, Instant from, Instant to, int totalSlots, int freeSlots, double occupancyRate,
                           int entries, int refused, int exits, Long averageStaySeconds, double rotation,
                           BigDecimal revenue, Map<String, Integer> incidents, int incidentsTotal) {
        public static StatsDto from(Parking p, Kpis k) {
            double rate = p.getTotalSlots() > 0
                    ? Math.round((p.getTotalSlots() - p.getFreeSlots()) * 1000.0 / p.getTotalSlots()) / 1000.0 : 0;
            return new StatsDto(p.getId(), k.from(), k.to(), p.getTotalSlots(), p.getFreeSlots(), rate, k.entries(),
                    k.refused(), k.exits(), k.averageStaySeconds(), k.rotation(), k.revenue(), k.incidents(),
                    k.incidentsTotal());
        }
    }

    public record OccupancyPointDto(Instant t, double rate, String method, int samples) {
        static OccupancyPointDto from(OccupancyForecast.Point p) {
            return new OccupancyPointDto(p.t(), p.rate(), p.method(), p.samples());
        }
    }

    /** Occupation des 24 dernières heures et prévision (GET /parkings/{id}/forecast). */
    public record ForecastDto(String parkingId, Instant generatedAt, double currentRate,
                              List<OccupancyPointDto> history, List<OccupancyPointDto> forecast) {
        public static ForecastDto from(String parkingId, OccupancyForecast.Result r) {
            return new ForecastDto(parkingId, Instant.now(), r.currentRate(),
                    r.history().stream().map(OccupancyPointDto::from).toList(),
                    r.forecast().stream().map(OccupancyPointDto::from).toList());
        }
    }

    public record OpenBarrierRequest(String reason) {}

    /** Erreur "problem+json" (RFC 9457). */
    public record Problem(String type, String title, int status, String detail) {
        public static Problem of(int status, String title, String detail) {
            return new Problem("about:blank", title, status, detail);
        }
    }

    /** Enveloppe des messages WebSocket (voir docs/contracts/README.md). */
    public record Envelope(String type, Object data, Instant ts) {
        public static Envelope of(String type, Object data) {
            return new Envelope(type, data, Instant.now());
        }
    }
}
