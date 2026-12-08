package tn.supcom.cot.api.controllers.repositories;

import com.mongodb.client.MongoClient;
import jakarta.enterprise.context.Dependent;
import jakarta.inject.Inject;
import org.bson.Document;
import org.bson.types.Binary;
import tn.supcom.cot.api.entities.Evidence;

import java.util.Date;

@Dependent
public class EvidenceRepository extends AbstractMongoRepository<Evidence> {

    @Inject
    public EvidenceRepository(MongoClient client) {
        super(client, "evidences");
    }

    @Override
    protected Evidence fromDocument(Document d) {
        var e = new Evidence();
        restoreBaseFields(e, d);
        e.setContentType(d.getString("contentType"));
        var data = d.get("data", Binary.class);
        e.setData(data == null ? new byte[0] : data.getData());
        e.setSha256(d.getString("sha256"));
        var captured = d.getDate("capturedAt");
        e.setCapturedAt(captured == null ? null : captured.toInstant());
        var received = d.getDate("receivedAt");
        e.setReceivedAt(received == null ? null : received.toInstant());
        return e;
    }

    @Override
    protected Document toDocument(Evidence e) {
        return baseDocument(e)
                .append("contentType", e.getContentType())
                .append("data", new Binary(e.getData()))
                .append("sha256", e.getSha256())
                .append("capturedAt", e.getCapturedAt() == null ? null : Date.from(e.getCapturedAt()))
                .append("receivedAt", e.getReceivedAt() == null ? null : Date.from(e.getReceivedAt()));
    }
}
