package tn.supcom.cot.api.controllers.managers;

import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.json.Json;
import jakarta.json.JsonObject;
import jakarta.persistence.EntityNotFoundException;
import tn.supcom.cot.api.boundaries.Dtos.ThingDto;
import tn.supcom.cot.api.controllers.repositories.DatumRepository;
import tn.supcom.cot.api.controllers.repositories.ThingRepository;
import tn.supcom.cot.api.entities.Datum;
import tn.supcom.cot.api.entities.Thing;
import tn.supcom.cot.api.mqtt.Topics;

import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.logging.Logger;

/** Objets connectés : traite les messages things/<id>/status et things/<id>/datum du contrat MQTT. */
@ApplicationScoped
public class ThingManager {
    private static final Logger LOG = Logger.getLogger(ThingManager.class.getName());

    @Inject
    private ThingRepository thingRepository;
    @Inject
    private DatumRepository datumRepository;
    @Inject
    private ParkingManager parkingManager;
    @Inject
    private AlertManager alertManager;
    @Inject
    private WebSocketManager webSocketManager;
    @Inject
    private AccessManager accessManager;

    public List<Thing> list(String parkingId, String state) {
        return thingRepository.findAll().stream()
                .filter(t -> parkingId == null || parkingId.equals(t.getParkingId()))
                .filter(t -> state == null || state.equals(t.getState()))
                .sorted(Comparator.comparing(Thing::getId))
                .toList();
    }

    public Thing find(String thingId) {
        return thingRepository.findById(thingId)
                .orElseThrow(() -> new EntityNotFoundException("Objet introuvable : " + thingId));
    }

    /** things/<thingId>/status : {"state":"online"|"offline", "parking": facultatif}. */
    public void updateStatus(String thingId, String s) {
        var json = parse(s);
        applyState(thingId, json.getString("parking", null), json.getString("state", Thing.OFFLINE),
                thingId + " hors ligne");
    }

    /**
     * bridges/<parkingId>/state : "1" quand le pont de la passerelle se connecte au cloud, "0" quand la liaison tombe
     * (Last Will publié par le broker du cloud). Pendant la coupure, la passerelle garde les messages et les envoie
     * au retour : l'alerte le dit à l'exploitant.
     */
    public void updateBridgeState(String parkingId, String payload) {
        var state = "1".equals(payload.trim()) ? Thing.ONLINE : Thing.OFFLINE;
        applyState(Topics.bridgeThing(parkingId), parkingId, state,
                "Liaison passerelle -> cloud coupée : les messages sont gardés sur la passerelle jusqu'au retour");
    }

    private void applyState(String thingId, String parkingId, String state, String offlineMessage) {
        var thing = thingRepository.findById(thingId).map(Versions::bump).orElseGet(() -> Thing.of(thingId));
        var wasOnline = Thing.ONLINE.equals(thing.getState());
        thing.setState(state);
        thing.setLastSeen(Instant.now());
        if (parkingId != null) thing.setParkingId(parkingId);
        thingRepository.save(thing);
        webSocketManager.broadcast("thing_status", ThingDto.from(thing), WebSocketManager.ADMIN);

        if (wasOnline && Thing.OFFLINE.equals(state) && thing.getParkingId() != null) {
            alertManager.raise(thing.getParkingId(), "thing_offline", null, null, offlineMessage);
        }
    }

    /** things/<thingId>/datum : le champ "event" choisit le traitement. */
    public void updateDatum(String thingId, byte[] payload) {
        var text = new String(payload, StandardCharsets.UTF_8);
        var json = parse(text);
        var event = json.getString("event", "unknown");
        var parkingId = json.getString("parking", null);

        datumRepository.save(Datum.of(thingId, event, parkingId, text));

        var thing = thingRepository.findById(thingId).map(Versions::bump).orElseGet(() -> Thing.of(thingId));
        thing.setState(Thing.ONLINE);
        thing.setLastSeen(Instant.now());
        thing.setLastDatum(text);
        if (parkingId != null) thing.setParkingId(parkingId);
        thingRepository.save(thing);
        webSocketManager.broadcast("thing_status", ThingDto.from(thing), WebSocketManager.ADMIN);

        if (parkingId == null) {
            LOG.warning("datum sans champ 'parking' (objet " + thingId + ", event " + event + ")");
            return;
        }
        switch (event) {
            case Topics.EVENT_SLOT_STATE -> parkingManager.applySlotState(
                    parkingId, json.getInt("slot"), json.getString("state"), json.getString("plate", null));
            case Topics.EVENT_BARRIER_STATE -> parkingManager.applyBarrierState(parkingId, json.getString("state"));
            case Topics.EVENT_VEHICLE_ENTERED -> accessManager.onVehicleEntered(
                    parkingId, json.getString("plate", null), json.getString("ts", null));
            case Topics.EVENT_VEHICLE_EXITED -> accessManager.onVehicleExited(
                    parkingId, json.getString("plate", null), json.getString("ts", null));
            default -> { }
        }
    }

    private static JsonObject parse(String text) {
        return Json.createReader(new StringReader(text)).readObject();
    }
}
