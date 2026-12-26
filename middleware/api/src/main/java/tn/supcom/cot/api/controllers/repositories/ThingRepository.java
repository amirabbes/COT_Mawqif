package tn.supcom.cot.api.controllers.repositories;

import tn.supcom.cot.core.controllers.repositories.AbstractMongoRepository;
import com.mongodb.client.MongoClient;
import jakarta.enterprise.context.Dependent;
import jakarta.inject.Inject;
import org.bson.Document;
import tn.supcom.cot.api.entities.Thing;

@Dependent
public class ThingRepository extends AbstractMongoRepository<Thing> {

    @Inject
    public ThingRepository(MongoClient client) {
        super(client, "things");
    }

    @Override
    protected Thing fromDocument(Document document) {
        var thing = new Thing();
        restoreBaseFields(thing, document);
        thing.setType(document.getString("type"));
        thing.setParkingId(document.getString("parkingId"));
        thing.setState(document.getString("state"));
        thing.setLastSeen(instant(document.getDate("lastSeen")));
        thing.setLastDatum(document.getString("lastDatum"));
        return thing;
    }

    @Override
    protected Document toDocument(Thing thing) {
        return baseDocument(thing)
                .append("type", thing.getType())
                .append("parkingId", thing.getParkingId())
                .append("state", thing.getState())
                .append("lastSeen", date(thing.getLastSeen()))
                .append("lastDatum", thing.getLastDatum());
    }
}
