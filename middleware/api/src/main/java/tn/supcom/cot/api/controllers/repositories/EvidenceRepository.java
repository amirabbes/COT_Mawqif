package tn.supcom.cot.api.controllers.repositories;

import tn.supcom.cot.core.controllers.repositories.AbstractMongoRepository;
import com.mongodb.client.MongoClient;
import jakarta.enterprise.context.Dependent;
import jakarta.inject.Inject;
import org.bson.Document;
import org.bson.types.Binary;
import tn.supcom.cot.api.entities.Evidence;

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
        e.setCapturedAt(instant(d.getDate("capturedAt")));
        e.setReceivedAt(instant(d.getDate("receivedAt")));
        return e;
    }

    @Override
    protected Document toDocument(Evidence e) {
        return baseDocument(e)
                .append("contentType", e.getContentType())
                .append("data", new Binary(e.getData()))
                .append("sha256", e.getSha256())
                .append("capturedAt", date(e.getCapturedAt()))
                .append("receivedAt", date(e.getReceivedAt()));
    }
}
