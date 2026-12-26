package tn.supcom.cot.api.controllers.repositories;

import tn.supcom.cot.core.controllers.repositories.AbstractMongoRepository;
import com.mongodb.client.MongoClient;
import jakarta.enterprise.context.Dependent;
import jakarta.inject.Inject;
import org.bson.Document;
import tn.supcom.cot.api.entities.Datum;

@Dependent
public class DatumRepository extends AbstractMongoRepository<Datum> {

    @Inject
    public DatumRepository(MongoClient client) {
        super(client, "data");
    }

    @Override
    protected Datum fromDocument(Document document) {
        var datum = new Datum();
        restoreBaseFields(datum, document);
        datum.setThingId(document.getString("thingId"));
        datum.setEvent(document.getString("event"));
        datum.setParkingId(document.getString("parkingId"));
        datum.setPayload(document.getString("payload"));
        datum.setReceivedAt(instant(document.getDate("receivedAt")));
        return datum;
    }

    @Override
    protected Document toDocument(Datum datum) {
        return baseDocument(datum)
                .append("thingId", datum.getThingId())
                .append("event", datum.getEvent())
                .append("parkingId", datum.getParkingId())
                .append("payload", datum.getPayload())
                .append("receivedAt", date(datum.getReceivedAt()));
    }
}
