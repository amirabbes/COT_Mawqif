package tn.supcom.cot.api.controllers.repositories;

import com.mongodb.client.MongoClient;
import jakarta.enterprise.context.Dependent;
import jakarta.inject.Inject;
import org.bson.Document;
import tn.supcom.cot.api.entities.BlacklistEntry;

@Dependent
public class BlacklistRepository extends AbstractMongoRepository<BlacklistEntry> {

    @Inject
    public BlacklistRepository(MongoClient client) {
        super(client, "blacklist");
    }

    public boolean delete(String plate) {
        return collection().deleteOne(new Document("_id", plate)).getDeletedCount() > 0;
    }

    @Override
    protected BlacklistEntry fromDocument(Document d) {
        var e = new BlacklistEntry();
        restoreBaseFields(e, d);
        e.setReason(d.getString("reason"));
        e.setAddedBy(d.getString("addedBy"));
        var created = d.getDate("createdAt");
        e.setCreatedAt(created == null ? null : created.toInstant());
        return e;
    }

    @Override
    protected Document toDocument(BlacklistEntry e) {
        return baseDocument(e)
                .append("reason", e.getReason())
                .append("addedBy", e.getAddedBy())
                .append("createdAt", e.getCreatedAt() == null ? null : java.util.Date.from(e.getCreatedAt()));
    }
}
