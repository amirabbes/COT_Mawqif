package tn.supcom.cot.api.controllers.repositories;

import tn.supcom.cot.core.controllers.repositories.AbstractMongoRepository;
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
        e.setCreatedAt(instant(d.getDate("createdAt")));
        return e;
    }

    @Override
    protected Document toDocument(BlacklistEntry e) {
        return baseDocument(e)
                .append("reason", e.getReason())
                .append("addedBy", e.getAddedBy())
                .append("createdAt", date(e.getCreatedAt()));
    }
}
