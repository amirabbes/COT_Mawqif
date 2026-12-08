package tn.supcom.cot.api.controllers.repositories;

import com.mongodb.client.MongoClient;
import com.mongodb.client.model.Sorts;
import jakarta.enterprise.context.Dependent;
import jakarta.inject.Inject;
import org.bson.Document;
import tn.supcom.cot.api.entities.Visit;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Optional;

@Dependent
public class VisitRepository extends AbstractMongoRepository<Visit> {

    @Inject
    public VisitRepository(MongoClient client) {
        super(client, "visits");
    }

    /** Véhicules à l'intérieur d'un parking. */
    public List<Visit> findInside(String parkingId) {
        return collection().find(new Document("parkingId", parkingId).append("status", Visit.INSIDE))
                .map(this::fromDocument).into(new ArrayList<>());
    }

    /** Dernier passage d'une plaque dans un parking, quel que soit son statut. */
    public Optional<Visit> findLatest(String parkingId, String plate) {
        var d = collection().find(new Document("parkingId", parkingId).append("plate", plate))
                .sort(Sorts.descending("entryAt")).first();
        return Optional.ofNullable(d).map(this::fromDocument);
    }

    /**
     * Passages qui touchent la période commençant à {@code since} : entrés ou sortis depuis, ou encore à l'intérieur.
     * Sert aux KPI et à la reconstitution de l'occupation (OccupancyForecast).
     */
    public List<Visit> findActiveSince(String parkingId, Instant since) {
        var from = Date.from(since);
        var filter = new Document("parkingId", parkingId).append("$or", List.of(
                new Document("entryAt", new Document("$gte", from)),
                new Document("exitAt", new Document("$gte", from)),
                new Document("status", Visit.INSIDE)));
        return collection().find(filter).map(this::fromDocument).into(new ArrayList<>());
    }

    /** Passages les plus récents d'abord ; filtres facultatifs. */
    public List<Visit> search(String parkingId, String status, String plate, int limit) {
        var filter = new Document();
        if (parkingId != null) filter.append("parkingId", parkingId);
        if (status != null) filter.append("status", status);
        if (plate != null) filter.append("plate", plate);
        return collection().find(filter).sort(Sorts.descending("_id")).limit(limit)
                .map(this::fromDocument).into(new ArrayList<>());
    }

    @Override
    protected Visit fromDocument(Document d) {
        var v = new Visit();
        restoreBaseFields(v, d);
        v.setParkingId(d.getString("parkingId"));
        v.setPlate(d.getString("plate"));
        v.setStatus(d.getString("status"));
        v.setDecision(d.getString("decision"));
        v.setMessage(d.getString("message"));
        v.setReservationId(d.getString("reservationId"));
        v.setEntryAt(instant(d.getDate("entryAt")));
        v.setExitAt(instant(d.getDate("exitAt")));
        var duration = d.get("durationSeconds");
        v.setDurationSeconds(duration instanceof Number n ? n.longValue() : null);
        var amount = d.get("amount");
        v.setAmount(amount instanceof Number n ? n.doubleValue() : null);
        return v;
    }

    @Override
    protected Document toDocument(Visit v) {
        return baseDocument(v)
                .append("parkingId", v.getParkingId())
                .append("plate", v.getPlate())
                .append("status", v.getStatus())
                .append("decision", v.getDecision())
                .append("message", v.getMessage())
                .append("reservationId", v.getReservationId())
                .append("entryAt", date(v.getEntryAt()))
                .append("exitAt", date(v.getExitAt()))
                .append("durationSeconds", v.getDurationSeconds())
                .append("amount", v.getAmount());
    }

    private static Instant instant(Date date) {
        return date == null ? null : date.toInstant();
    }

    private static Date date(Instant instant) {
        return instant == null ? null : Date.from(instant);
    }
}
