package tn.supcom.cot.api.controllers.repositories;

import com.mongodb.client.MongoClient;
import jakarta.enterprise.context.Dependent;
import jakarta.inject.Inject;
import org.bson.Document;
import tn.supcom.cot.api.entities.Alert;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

@Dependent
public class AlertRepository extends AbstractMongoRepository<Alert> {

    @Inject
    public AlertRepository(MongoClient client) {
        super(client, "alerts");
    }

    /** Alertes d'un parking créées depuis {@code since} (KPI « incidents »). */
    public List<Alert> findByParkingSince(String parkingId, Instant since) {
        return collection().find(new Document("parkingId", parkingId)
                        .append("createdAt", new Document("$gte", Date.from(since))))
                .map(this::fromDocument).into(new ArrayList<>());
    }

    @Override
    protected Alert fromDocument(Document document) {
        var alert = new Alert();
        restoreBaseFields(alert, document);
        alert.setParkingId(document.getString("parkingId"));
        alert.setType(document.getString("type"));
        alert.setStatus(document.getString("status"));
        alert.setSlot(document.getInteger("slot"));
        alert.setPlate(document.getString("plate"));
        alert.setMessage(document.getString("message"));
        var createdAt = document.getDate("createdAt");
        alert.setCreatedAt(createdAt == null ? null : createdAt.toInstant());
        var acknowledgedAt = document.getDate("acknowledgedAt");
        alert.setAcknowledgedAt(acknowledgedAt == null ? null : acknowledgedAt.toInstant());
        alert.setEvidenceSha256(document.getString("evidenceSha256"));
        var capturedAt = document.getDate("evidenceCapturedAt");
        alert.setEvidenceCapturedAt(capturedAt == null ? null : capturedAt.toInstant());
        return alert;
    }

    @Override
    protected Document toDocument(Alert alert) {
        return baseDocument(alert)
                .append("parkingId", alert.getParkingId())
                .append("type", alert.getType())
                .append("status", alert.getStatus())
                .append("slot", alert.getSlot())
                .append("plate", alert.getPlate())
                .append("message", alert.getMessage())
                .append("createdAt", alert.getCreatedAt() == null ? null : Date.from(alert.getCreatedAt()))
                .append("acknowledgedAt", alert.getAcknowledgedAt() == null ? null : Date.from(alert.getAcknowledgedAt()))
                .append("evidenceSha256", alert.getEvidenceSha256())
                .append("evidenceCapturedAt", alert.getEvidenceCapturedAt() == null ? null : Date.from(alert.getEvidenceCapturedAt()));
    }
}
