package tn.supcom.cot.api.controllers.managers;

import org.junit.jupiter.api.Test;
import tn.supcom.cot.api.entities.Thing;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SuppressWarnings("unchecked")
class ThingDescriptionsTest {

    final ThingDescriptions wot = new ThingDescriptions("http://localhost:8081/api/v1", "mqtts://localhost:1882",
            "coaps://passerelle.local:5684/");

    static Thing thing(String id, String parking) {
        var t = Thing.of(id);
        t.setParkingId(parking);
        return t;
    }

    static Map<String, Object> m(Object o) { return (Map<String, Object>) o; }
    static List<Object> l(Object o) { return (List<Object>) o; }
    static Map<String, Object> firstForm(Map<String, Object> affordance) { return m(l(affordance.get("forms")).get(0)); }

    @Test
    void everyThingHasTheMandatoryTdFields() {
        for (var id : List.of("camera-entree", "camera-interieure", "capteur-distance", "place-03", "barriere", "passerelle")) {
            var td = wot.describe(thing(id, "parking-1"));
            assertEquals(ThingDescriptions.TD_CONTEXT, l(td.get("@context")).get(0), id);
            assertEquals("urn:mawqif:thing:" + id, td.get("id"));
            assertEquals(id, td.get("title"));
            assertEquals("http://localhost:8081/api/v1/", td.get("base"), "base se termine par /");
            assertEquals(List.of("bearer_sc"), td.get("security"));
            var defs = m(td.get("securityDefinitions"));
            assertTrue(defs.containsKey("bearer_sc") && defs.containsKey("mqtt_sc"));
            var props = m(td.get("properties"));
            assertTrue(props.containsKey("etat") && props.containsKey("connexion"), id);
        }
    }

    @Test
    void statusIsObservedOnTheRetainedMqttTopic() {
        var form = firstForm(m(m(wot.describe(thing("place-03", "parking-1")).get("properties")).get("connexion")));
        assertEquals("mqtts://localhost:1882", form.get("href"));
        assertEquals("things/place-03/status", form.get("mqv:filter"));
        assertEquals(true, form.get("mqv:retain"));
        assertEquals(List.of("mqtt_sc"), form.get("security"));
        assertEquals(List.of("observeproperty", "unobserveproperty"), form.get("op"));
    }

    @Test
    void barrierExposesTheOpenActionThroughTheBackendOnly() {
        var td = wot.describe(thing("barriere", "parking-1"));
        var open = m(m(td.get("actions")).get("ouvrir"));
        var form = firstForm(open);
        assertEquals("parkings/parking-1/barrier/open", form.get("href"));
        assertEquals("POST", form.get("htv:methodName"));
        assertEquals(false, open.get("safe"));
        assertNull(open.get("uriVariables"));
        assertEquals(List.of("reason"), m(open.get("input")).get("required"));
        // Aucun formulaire ne publie sur le topic de commande : seul le backend commande la barrière.
        assertFalse(td.toString().contains("/cmd"));
        assertTrue(m(td.get("events")).containsKey("accuseCommande"));
    }

    @Test
    void barrierWithoutParkingUsesAUriVariable() {
        var open = m(m(wot.describe(thing("barriere", null)).get("actions")).get("ouvrir"));
        assertEquals("parkings/{parkingId}/barrier/open", firstForm(open).get("href"));
        assertNotNull(open.get("uriVariables"));
    }

    @Test
    void eventsFollowTheMqttContract() {
        var entree = m(wot.describe(thing("camera-entree", "parking-1")).get("events"));
        assertEquals(List.of("vehiculeEntre", "vehiculeSorti"), List.copyOf(entree.keySet()));
        var entered = m(entree.get("vehiculeEntre"));
        assertEquals("things/camera-entree/datum", firstForm(entered).get("mqv:filter"));
        var data = m(entered.get("data"));
        assertEquals("vehicle_entered", m(m(data.get("properties")).get("event")).get("const"));
        assertEquals(List.of("event", "parking", "plate", "ts"), data.get("required"));

        var interieure = m(wot.describe(thing("camera-interieure", "parking-1")).get("events"));
        assertEquals("alerts/parking-1/wrong_parking", firstForm(m(interieure.get("mauvaisStationnement"))).get("mqv:filter"));

        var place = m(wot.describe(thing("place-03", "parking-1")).get("events"));
        assertTrue(place.containsKey("etatPlace"));

        var passerelle = m(wot.describe(thing("passerelle", null)).get("events"));
        assertEquals("alerts/+/parking_full", firstForm(m(passerelle.get("parkingComplet"))).get("mqv:filter"));
    }

    @Test
    void onlyTheBarrierHasActions() {
        for (var id : List.of("camera-entree", "capteur-distance", "place-01", "passerelle")) {
            assertNull(wot.describe(thing(id, "parking-1")).get("actions"), id);
        }
    }

    @Test
    void sensorsCanBeObservedOnTheCoapGatewayWithTheirOwnKey() {
        var td = wot.describe(thing("place-03", "parking-1"));
        var psk = m(m(td.get("securityDefinitions")).get("psk_sc"));
        assertEquals("psk", psk.get("scheme"));
        assertEquals("place-03", psk.get("identity"));

        var forms = l(m(m(td.get("events")).get("etatPlace")).get("forms"));
        assertEquals(2, forms.size(), "MQTT puis CoAP");
        var coap = m(forms.get(1));
        assertEquals("coaps://passerelle.local:5684/things/place-03/datum", coap.get("href"));
        assertEquals("cov:observe", coap.get("subprotocol"));
        assertEquals(List.of("psk_sc"), coap.get("security"));
        assertTrue(m(l(td.get("@context")).get(1)).containsKey("cov"));
    }

    @Test
    void onlySensorsGetCoapForms() {
        for (var id : List.of("camera-entree", "barriere", "passerelle")) {
            var td = wot.describe(thing(id, "parking-1"));
            assertFalse(td.toString().contains("coaps://"), id);
            assertFalse(m(td.get("securityDefinitions")).containsKey("psk_sc"), id);
        }
        var withoutGateway = new ThingDescriptions("http://x/", "mqtts://x", " ").describe(thing("place-01", "parking-1"));
        assertFalse(withoutGateway.toString().contains("coaps://"));
    }
}
