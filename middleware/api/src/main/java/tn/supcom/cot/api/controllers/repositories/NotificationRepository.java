package tn.supcom.cot.api.controllers.repositories;

import com.mongodb.client.MongoClient;
import com.mongodb.client.model.Sorts;
import jakarta.enterprise.context.Dependent;
import jakarta.inject.Inject;
import org.bson.Document;
import tn.supcom.cot.api.entities.Notification;

import java.util.ArrayList;
import java.util.Date;
import java.util.List;

@Dependent
public class NotificationRepository extends AbstractMongoRepository<Notification> {

    @Inject
    public NotificationRepository(MongoClient client) {
        super(client, "notifications");
    }

    /** Notifications d'un automobiliste, les plus récentes d'abord. */
    public List<Notification> findByOwner(String ownerId, int limit) {
        return collection().find(new Document("ownerId", ownerId)).sort(Sorts.descending("createdAt")).limit(limit)
                .map(this::fromDocument).into(new ArrayList<>());
    }

    @Override
    protected Notification fromDocument(Document d) {
        var n = new Notification();
        restoreBaseFields(n, d);
        n.setOwnerId(d.getString("ownerId"));
        n.setAlertId(d.getString("alertId"));
        n.setParkingId(d.getString("parkingId"));
        n.setType(d.getString("type"));
        n.setTitle(d.getString("title"));
        n.setMessage(d.getString("message"));
        n.setPlate(d.getString("plate"));
        n.setSlot(d.getInteger("slot"));
        n.setEvidence(Boolean.TRUE.equals(d.getBoolean("evidence")));
        var created = d.getDate("createdAt");
        n.setCreatedAt(created == null ? null : created.toInstant());
        var read = d.getDate("readAt");
        n.setReadAt(read == null ? null : read.toInstant());
        return n;
    }

    @Override
    protected Document toDocument(Notification n) {
        return baseDocument(n)
                .append("ownerId", n.getOwnerId())
                .append("alertId", n.getAlertId())
                .append("parkingId", n.getParkingId())
                .append("type", n.getType())
                .append("title", n.getTitle())
                .append("message", n.getMessage())
                .append("plate", n.getPlate())
                .append("slot", n.getSlot())
                .append("evidence", n.isEvidence())
                .append("createdAt", n.getCreatedAt() == null ? null : Date.from(n.getCreatedAt()))
                .append("readAt", n.getReadAt() == null ? null : Date.from(n.getReadAt()));
    }
}
