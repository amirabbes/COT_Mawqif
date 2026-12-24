package tn.supcom.cot.api.controllers.managers;

import tn.supcom.cot.api.entities.Thing;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Web of Things : décrit chaque objet par une Thing Description W3C (TD 1.1, JSON-LD).
 * <p>
 * La TD dit ce que l'objet expose (propriétés, actions, événements) et comment y accéder :
 * HTTP pour l'API du backend, MQTT pour les messages du contrat ({@code docs/contracts/mqtt-contract.md}),
 * CoAP sur DTLS (Observe) pour les capteurs reliés au serveur CoAPS de la passerelle ({@code coap-gateway/}).
 * Elle ne dépend que de l'identifiant, du type et du parking : un objet simulé et un objet réel
 * (Raspberry Pi) ont la même description.
 * <p>
 * Classe sans état ni dépendance (testable sans serveur) : les TD sont des {@code Map} que JSON-B sérialise.
 */
public final class ThingDescriptions {

    public static final String MEDIA_TYPE = "application/td+json";
    public static final String TD_CONTEXT = "https://www.w3.org/2022/wot/td/v1.1";
    public static final String MQTT_VOCAB = "https://www.w3.org/2019/wot/mqtt#";
    public static final String COAP_VOCAB = "http://www.example.org/coap-binding#";
    static final String JSON = "application/json";

    /**
     * apiBase : adresse de l'API se terminant par "/" (ex. http://localhost:8081/api/v1/) ; mqttHref : broker
     * (ex. mqtts://localhost:1882) ; coapHref : serveur CoAPS de la passerelle (ex. coaps://localhost:5684),
     * null si les capteurs ne passent pas par CoAP.
     */
    private final String apiBase;
    private final String mqttHref;
    private final String coapHref;

    public ThingDescriptions(String apiBase, String mqttHref, String coapHref) {
        this.apiBase = apiBase.endsWith("/") ? apiBase : apiBase + "/";
        this.mqttHref = mqttHref;
        this.coapHref = coapHref == null || coapHref.isBlank() ? null
                : coapHref.endsWith("/") ? coapHref.substring(0, coapHref.length() - 1) : coapHref;
    }

    /** Objets reliés en CoAP : les capteurs (places et capteur de distance), voir coap-gateway/coap_gateway/rules.py. */
    static boolean viaCoap(String type) {
        return Thing.DISTANCE_SENSOR.equals(type);
    }

    public Map<String, Object> describe(Thing thing) {
        var id = thing.getId();
        var type = thing.getType() != null ? thing.getType() : Thing.typeFromId(id);
        var parking = thing.getParkingId();

        var td = new LinkedHashMap<String, Object>();
        var coap = coapHref != null && viaCoap(type);
        td.put("@context", List.of(TD_CONTEXT, coap ? map("mqv", MQTT_VOCAB, "cov", COAP_VOCAB) : map("mqv", MQTT_VOCAB)));
        td.put("id", "urn:mawqif:thing:" + id);
        td.put("@type", "Thing");
        td.put("title", id);
        td.put("description", describeType(id, type));
        td.put("version", Map.of("instance", "1.0.0"));
        td.put("base", apiBase);
        var security = map(
                "bearer_sc", map("scheme", "bearer", "format", "jwt", "in", "header", "name", "Authorization",
                        "description", "Jeton d'accès du service IAM (POST /iam/v1/auth/token)"),
                "mqtt_sc", map("scheme", "basic",
                        "description", "Identifiant et mot de passe du broker (MQTT_USER / MQTT_PASSWORD)"));
        if (coap) {
            security.put("psk_sc", map("scheme", "psk", "identity", id,
                    "description", "DTLS 1.2 avec clé pré-partagée propre au capteur (dérivée de COAP_PSK_SECRET)"));
        }
        td.put("securityDefinitions", security);
        td.put("security", List.of("bearer_sc"));

        var properties = new LinkedHashMap<String, Object>();
        properties.put("etat", map(
                "title", "État de l'objet vu par le backend",
                "type", "object",
                "readOnly", true,
                "properties", map(
                        "id", str(),
                        "type", enumOf(Thing.CAMERA, Thing.DISTANCE_SENSOR, Thing.BARRIER, Thing.GATEWAY),
                        "parkingId", str(),
                        "state", enumOf(Thing.ONLINE, Thing.OFFLINE),
                        "lastSeen", map("type", "string", "format", "date-time"),
                        "lastDatum", map("type", "string", "description", "dernier message datum (JSON)")),
                "forms", List.of(http("things/" + id, "readproperty", "GET"))));
        properties.put("connexion", map(
                "title", "En ligne / hors ligne",
                "description", "Publié à la connexion ; le Last Will MQTT publie offline si l'objet disparaît.",
                "type", "object",
                "readOnly", true,
                "observable", true,
                "properties", map("state", enumOf(Thing.ONLINE, Thing.OFFLINE), "ts", dateTime()),
                "required", List.of("state"),
                "forms", List.of(subscribe("things/" + id + "/status", List.of("observeproperty", "unobserveproperty"), true))));
        td.put("properties", properties);

        var actions = new LinkedHashMap<String, Object>();
        var events = new LinkedHashMap<String, Object>();
        var datum = "things/" + id + "/datum";
        var alerts = "alerts/" + (parking != null ? parking : "+") + "/";

        switch (type) {
            case Thing.CAMERA -> {
                if (id.contains("entree")) {
                    events.put("vehiculeEntre", event("Plaque lue à l'entrée : le backend décide d'ouvrir ou non",
                            datum, datumSchema("vehicle_entered", map("plate", str()), "plate")));
                    events.put("vehiculeSorti", event("Plaque lue à la sortie : durée et montant calculés par le backend",
                            datum, datumSchema("vehicle_exited", map("plate", str()), "plate")));
                } else {
                    events.put("mauvaisStationnement", event("Véhicule mal garé, avec photo horodatée (preuve)",
                            alerts + "wrong_parking", map(
                                    "type", "object",
                                    "properties", map("slot", integer(), "plate", str(), "reason", str(), "ts", dateTime(),
                                            "evidence", map("type", "object", "properties", map(
                                                    "contentType", enumOf("image/png", "image/jpeg"),
                                                    "capturedAt", dateTime(),
                                                    "data", map("type", "string", "contentEncoding", "base64")))),
                                    "required", List.of("ts"))));
                }
            }
            case Thing.DISTANCE_SENSOR -> {
                if (id.startsWith("place")) {
                    events.put("etatPlace", event("La place devient libre ou occupée",
                            datum, datumSchema("slot_state",
                                    map("slot", integer(), "state", enumOf("free", "occupied"), "plate", str()),
                                    "slot", "state")));
                } else {
                    events.put("mesureDistance", event("Mesure brute du capteur de distance",
                            datum, datumSchema("distance_reading",
                                    map("distance_cm", map("type", "number", "minimum", 0, "unit", "cm")),
                                    "distance_cm")));
                }
            }
            case Thing.BARRIER -> {
                actions.put("ouvrir", openAction(parking));
                events.put("etatBarriere", event("Position réelle de la barrière",
                        datum, datumSchema("barrier_state", map("state", enumOf("open", "closed")), "state")));
                events.put("accuseCommande", event("Accusé de réception d'une commande signée",
                        "things/" + id + "/ack", map(
                                "type", "object",
                                "properties", map("cmdId", str(), "result", enumOf("executed", "rejected"),
                                        "reason", str(), "ts", dateTime()),
                                "required", List.of("cmdId", "result"))));
            }
            case Thing.GATEWAY -> {
                events.put("parkingComplet", event("Règle en périphérie : véhicule à l'entrée alors que tout est occupé",
                        alerts + "parking_full", map("type", "object",
                                "properties", map("plate", str(), "message", str(), "ts", dateTime()))));
                events.put("barriereBloquee", event("Règle en périphérie : barrière restée ouverte trop longtemps",
                        alerts + "thing_offline", map("type", "object",
                                "properties", map("thing", str(), "message", str(), "ts", dateTime()))));
            }
            default -> { }
        }
        if (coap) {
            // Les mêmes événements, lus directement sur la passerelle : CoAP Observe sur la dernière mesure.
            for (var e : events.values()) {
                @SuppressWarnings("unchecked") var event = (Map<String, Object>) e;
                var forms = new ArrayList<Object>((List<?>) event.get("forms"));
                forms.add(map("href", coapHref + "/" + datum, "op", List.of("subscribeevent", "unsubscribeevent"),
                        "contentType", JSON, "cov:method", "GET", "subprotocol", "cov:observe",
                        "security", List.of("psk_sc")));
                event.put("forms", forms);
            }
        }
        if (!actions.isEmpty()) td.put("actions", actions);
        if (!events.isEmpty()) td.put("events", events);

        var links = new ArrayList<Map<String, Object>>();
        if (parking != null) {
            links.add(map("rel", "collection", "href", "parkings/" + parking, "type", JSON));
        }
        links.add(map("rel", "service-doc", "href", "https://www.w3.org/TR/wot-thing-description11/", "type", "text/html"));
        td.put("links", links);
        return td;
    }

    /** L'ouverture passe par le backend (rôle OPERATOR) : il signe la commande et la publie sur things/barriere/cmd. */
    private Map<String, Object> openAction(String parking) {
        var form = http(parking != null ? "parkings/" + parking + "/barrier/open" : "parkings/{parkingId}/barrier/open",
                "invokeaction", "POST");
        form.put("response", map("contentType", JSON, "htv:statusCodeValue", 202));
        var action = map(
                "title", "Ouvrir la barrière",
                "description", "Commande signée HMAC-SHA256, valable 10 s ; le résultat arrive par l'événement accuseCommande. "
                        + "Aucun autre composant (passerelle, agent IA) ne peut publier de commande.",
                "safe", false,
                "idempotent", false,
                "synchronous", false,
                "input", map("type", "object",
                        "properties", map("reason", map("type", "string", "minLength", 3, "maxLength", 200)),
                        "required", List.of("reason")),
                "output", map("type", "object", "properties", map(
                        "id", str(), "thingId", str(), "command", str(),
                        "status", str(), "issuedAt", dateTime(), "expiresAt", dateTime())),
                "forms", List.of(form));
        if (parking == null) action.put("uriVariables", map("parkingId", str()));
        return action;
    }

    private static String describeType(String id, String type) {
        return switch (type) {
            case Thing.CAMERA -> id.contains("entree")
                    ? "Caméra d'entrée : lecture des plaques à l'entrée et à la sortie"
                    : "Caméra intérieure : détection des mauvais stationnements, avec photo";
            case Thing.DISTANCE_SENSOR -> id.startsWith("place")
                    ? "Capteur de présence d'une place de stationnement"
                    : "Capteur de distance (détection d'un véhicule)";
            case Thing.BARRIER -> "Barrière motorisée : n'exécute que les commandes signées par le backend";
            case Thing.GATEWAY -> "Passerelle IoT (Node-RED, Raspberry Pi) : règles en périphérie, observe et signale";
            default -> "Objet connecté Mawqif";
        };
    }

    // ---------- Formulaires ----------

    private Map<String, Object> http(String href, String op, String method) {
        return map("href", href, "op", op, "htv:methodName", method, "contentType", JSON);
    }

    private Map<String, Object> subscribe(String topic, Object op, boolean retain) {
        var form = map("href", mqttHref, "op", op, "contentType", JSON,
                "mqv:controlPacket", "subscribe", "mqv:filter", topic, "mqv:qos", "1",
                "security", List.of("mqtt_sc"));
        if (retain) form.put("mqv:retain", true);
        return form;
    }

    private Map<String, Object> event(String description, String topic, Map<String, Object> data) {
        return map("description", description, "data", data,
                "forms", List.of(subscribe(topic, List.of("subscribeevent", "unsubscribeevent"), false)));
    }

    /** Message datum du contrat : event constant, parking et ts obligatoires, plus les champs propres. */
    private static Map<String, Object> datumSchema(String event, Map<String, Object> fields, String... required) {
        var props = map("event", map("type", "string", "const", event), "parking", str());
        props.putAll(fields);
        props.put("ts", dateTime());
        var req = new ArrayList<>(List.of("event", "parking"));
        req.addAll(List.of(required));
        req.add("ts");
        return map("type", "object", "properties", props, "required", req,
                "description", "Les messages datum d'un objet partagent son topic : filtrer sur le champ event.");
    }

    // ---------- Schémas ----------

    private static Map<String, Object> str() { return map("type", "string"); }
    private static Map<String, Object> integer() { return map("type", "integer", "minimum", 1); }
    private static Map<String, Object> dateTime() { return map("type", "string", "format", "date-time"); }
    private static Map<String, Object> enumOf(String... values) { return map("type", "string", "enum", List.of(values)); }

    /** Map ordonnée (l'ordre des clés reste lisible dans le JSON) : clé, valeur, clé, valeur… */
    static Map<String, Object> map(Object... kv) {
        var m = new LinkedHashMap<String, Object>();
        for (int i = 0; i < kv.length; i += 2) m.put((String) kv[i], kv[i + 1]);
        return m;
    }
}
