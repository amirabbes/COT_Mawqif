package tn.supcom.cot.api.controllers.repositories;

import tn.supcom.cot.core.controllers.repositories.AbstractMongoRepository;
import com.mongodb.client.MongoClient;
import jakarta.enterprise.context.Dependent;
import jakarta.inject.Inject;
import org.bson.Document;
import tn.supcom.cot.api.entities.BarrierCommand;

@Dependent
public class BarrierCommandRepository extends AbstractMongoRepository<BarrierCommand> {

    @Inject
    public BarrierCommandRepository(MongoClient client) {
        super(client, "barrier_commands");
    }

    @Override
    protected BarrierCommand fromDocument(Document document) {
        var command = new BarrierCommand();
        restoreBaseFields(command, document);
        command.setThingId(document.getString("thingId"));
        command.setParkingId(document.getString("parkingId"));
        command.setCommand(document.getString("command"));
        command.setReason(document.getString("reason"));
        command.setStatus(document.getString("status"));
        command.setIssuedAt(instant(document.getDate("issuedAt")));
        command.setExpiresAt(instant(document.getDate("expiresAt")));
        command.setSig(document.getString("sig"));
        return command;
    }

    @Override
    protected Document toDocument(BarrierCommand command) {
        return baseDocument(command)
                .append("thingId", command.getThingId())
                .append("parkingId", command.getParkingId())
                .append("command", command.getCommand())
                .append("reason", command.getReason())
                .append("status", command.getStatus())
                .append("issuedAt", date(command.getIssuedAt()))
                .append("expiresAt", date(command.getExpiresAt()))
                .append("sig", command.getSig());
    }
}
