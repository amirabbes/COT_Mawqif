package tn.supcom.cot.api.controllers.managers;

import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import jakarta.annotation.Resource;
import jakarta.ejb.LocalBean;
import jakarta.ejb.Singleton;
import jakarta.ejb.Startup;
import jakarta.enterprise.concurrent.ManagedScheduledExecutorService;
import jakarta.enterprise.inject.Instance;
import jakarta.inject.Inject;
import org.eclipse.microprofile.config.Config;
import org.eclipse.microprofile.config.ConfigProvider;
import org.eclipse.paho.mqttv5.client.IMqttToken;
import org.eclipse.paho.mqttv5.client.MqttAsyncClient;
import org.eclipse.paho.mqttv5.client.MqttCallback;
import org.eclipse.paho.mqttv5.client.MqttClientException;
import org.eclipse.paho.mqttv5.client.MqttConnectionOptions;
import org.eclipse.paho.mqttv5.client.MqttDisconnectResponse;
import org.eclipse.paho.mqttv5.client.persist.MemoryPersistence;
import org.eclipse.paho.mqttv5.common.MqttException;
import org.eclipse.paho.mqttv5.common.MqttMessage;
import org.eclipse.paho.mqttv5.common.packet.MqttProperties;
import tn.supcom.cot.api.mqtt.Topics;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.FileInputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;

/**
 * Client MQTT du backend (base : version du prof, avec corrections).
 * Écoute things/+/status, things/+/datum, things/+/ack et alerts/+/+ ; publie les commandes (things/<id>/cmd).
 *
 * Corrections par rapport à cot.zip :
 *  - l'identifiant client utilise bien mqtt.client.id (avant : "null#uuid") ;
 *  - on s'abonne aussi à datum et ack (avant : datum n'était jamais reçu) ;
 *  - les abonnements sont refaits à chaque (re)connexion ;
 *  - session persistante (identifiant fixe, cleanStart = false) : le broker garde les messages QoS 1 reçus pendant un
 *    redémarrage du backend et les envoie au retour. Un seul backend à la fois par identifiant (mqtt.client.id) ;
 *  - broker absent au démarrage : l'API démarre quand même et la connexion est réessayée ;
 *  - à l'arrêt, le client est vraiment fermé : sinon il se reconnectait seul après un redéploiement ;
 *  - une exception dans un message ne coupe plus le client.
 * mTLS : si mqtt.broker.keystore.path est défini, le backend présente son certificat client (CN=cot-middleware) ;
 * le broker en fait son identité et applique infra/mosquitto/acl.
 */
@Singleton
@Startup
@LocalBean
public class MqttManager implements MqttCallback {
    private static final Logger LOG = Logger.getLogger(MqttManager.class.getName());

    private final Config config = ConfigProvider.getConfig();
    private final String mqttBrokerUrl = config.getValue("mqtt.broker.url", String.class);
    private final String configuredClientId = config.getValue("mqtt.client.id", String.class);
    private final String mqttUsername = config.getValue("mqtt.broker.username", String.class);
    private final String mqttPassword = config.getValue("mqtt.broker.password", String.class);
    private final String trustStorePath = config.getValue("mqtt.broker.truststore.path", String.class);
    private final String trustStorePassword = config.getValue("mqtt.broker.truststore.password", String.class);
    private final String keyStorePath = config.getOptionalValue("mqtt.broker.keystore.path", String.class)
            .filter(p -> !p.isBlank()).orElse(null);
    private final String keyStorePassword = config.getOptionalValue("mqtt.broker.keystore.password", String.class)
            .orElse(trustStorePassword);

    /** Durée pendant laquelle le broker garde la session (et les messages) d'un backend absent. */
    private static final long SESSION_EXPIRY_SECONDS = 24 * 3600;

    private static final long CONNECT_TIMEOUT_MS = 10_000;
    private static final long RETRY_SECONDS = 5;

    @Resource
    private ManagedScheduledExecutorService executor;
    private MqttAsyncClient mqttClient;
    private MqttConnectionOptions options;
    private volatile boolean stopping;

    @Inject
    private ThingManager thingManager;
    @Inject
    private AlertManager alertManager;
    // Instance<> casse le cycle MqttManager -> CommandManager -> MqttManager.
    @Inject
    private Instance<CommandManager> commandManager;

    @PostConstruct
    public void init() {
        try {
            var ks = KeyStore.getInstance("JKS");
            try (var fis = new FileInputStream(trustStorePath)) {
                ks.load(fis, trustStorePassword.toCharArray());
            }
            var tmf = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
            tmf.init(ks);
            var tlsContext = SSLContext.getInstance("TLSv1.3");
            tlsContext.init(keyManagers(), tmf.getTrustManagers(), null);

            mqttClient = new MqttAsyncClient(mqttBrokerUrl, configuredClientId, new MemoryPersistence());
            mqttClient.setCallback(this); // avant connect() : sinon connectComplete n'est pas appelé

            options = new MqttConnectionOptions();
            options.setCleanStart(false);
            options.setSessionExpiryInterval(SESSION_EXPIRY_SECONDS);
            options.setUserName(mqttUsername);
            options.setPassword(mqttPassword.getBytes(StandardCharsets.UTF_8));
            options.setAutomaticReconnect(true);
            options.setMaxReconnectDelay(15_000);   // ms (128 s par défaut)
            options.setSocketFactory(tlsContext.getSocketFactory());

        } catch (Exception e) {
            throw new RuntimeException("MQTT Client Initialisation Failed!", e); // certificats ou configuration
        }
        connect();
    }

    /**
     * Première connexion. Broker injoignable : on réessaie en arrière-plan, sinon toute l'API resterait arrêtée.
     * Ensuite, les reconnexions sont faites par le client lui-même (automaticReconnect).
     */
    private void connect() {
        if (stopping || mqttClient.isConnected()) return;
        try {
            mqttClient.connect(options).waitForCompletion(CONNECT_TIMEOUT_MS);
        } catch (MqttException e) {
            LOG.warning("MQTT : broker injoignable, nouvel essai dans " + RETRY_SECONDS + " s (" + e.getMessage() + ")");
            if (!stopping) executor.schedule(this::connect, RETRY_SECONDS, TimeUnit.SECONDS);
        }
    }

    /** Certificat client (PKCS12) pour le TLS mutuel ; null : TLS simple (le broker refusera s'il exige un certificat). */
    private javax.net.ssl.KeyManager[] keyManagers() throws Exception {
        if (keyStorePath == null) {
            LOG.warning("MQTT : aucun certificat client (mqtt.broker.keystore.path) : TLS sans authentification mutuelle");
            return null;
        }
        var ks = KeyStore.getInstance("PKCS12");
        try (var fis = new FileInputStream(keyStorePath)) {
            ks.load(fis, keyStorePassword.toCharArray());
        }
        var kmf = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(ks, keyStorePassword.toCharArray());
        LOG.info("MQTT : TLS mutuel avec le certificat client " + keyStorePath);
        return kmf.getKeyManagers();
    }

    @PreDestroy
    public void cleanUp() {
        stopping = true;
        if (mqttClient == null) return;
        options.setAutomaticReconnect(false); // même si la liaison est coupée à cet instant
        try {
            if (mqttClient.isConnected()) mqttClient.disconnect(1000).waitForCompletion(3000);
        } catch (MqttException e) {
            LOG.log(Level.FINE, "MQTT : déconnexion incomplète", e);
        }
        try {
            mqttClient.close(true);
        } catch (MqttException e) {
            LOG.log(Level.WARNING, "MQTT : fermeture du client impossible", e);
        }
    }

    public boolean isConnected() {
        return mqttClient != null && mqttClient.isConnected();
    }

    public void publish(String topic, byte[] payload, int qos, boolean retained) throws MqttException {
        mqttClient.publish(topic, new MqttMessage(payload, qos, retained, null));
    }

    // ---------- MqttCallback ----------

    @Override
    public void connectComplete(boolean reconnect, String serverURI) {
        try {
            for (var filter : new String[]{Topics.SUB_STATUS, Topics.SUB_DATUM, Topics.SUB_ACK, Topics.SUB_ALERTS, Topics.SUB_BRIDGES}) {
                mqttClient.subscribe(filter, 1);
            }
            LOG.info("MQTT connecté (" + serverURI + "), abonnements faits" + (reconnect ? " (reconnexion)" : ""));
        } catch (MqttException e) {
            LOG.log(Level.SEVERE, "MQTT : abonnement impossible", e);
        }
    }

    @Override
    public void messageArrived(String topic, MqttMessage message) throws MqttException {
        // Arrêt en cours : une exception évite l'accusé de réception, le broker renverra le message au prochain démarrage.
        if (stopping) throw new MqttException(MqttClientException.REASON_CODE_CLIENT_DISCONNECTING);
        var parts = topic.split("/");
        var payload = message.getPayload();
        try {
            if (parts.length == 3 && "things".equals(parts[0])) {
                switch (parts[2]) {
                    case Topics.STATUS -> thingManager.updateStatus(parts[1], new String(payload, StandardCharsets.UTF_8));
                    case Topics.DATUM -> thingManager.updateDatum(parts[1], payload);
                    case Topics.ACK -> commandManager.get().onAck(parts[1], payload);
                    default -> LOG.fine("Topic ignoré : " + topic);
                }
            } else if (parts.length == 3 && "bridges".equals(parts[0]) && "state".equals(parts[2])) {
                thingManager.updateBridgeState(parts[1], new String(payload, StandardCharsets.UTF_8));
            } else if (parts.length == 3 && "alerts".equals(parts[0])) {
                alertManager.onAlert(parts[1], parts[2], payload);
            } else {
                LOG.fine("Topic hors contrat ignoré : " + topic);
            }
        } catch (Exception e) {
            LOG.log(Level.WARNING, "Message MQTT invalide sur " + topic, e);
        }
    }

    @Override
    public void disconnected(MqttDisconnectResponse disconnectResponse) {
        LOG.warning("MQTT déconnecté : " + disconnectResponse.getReasonString());
    }

    @Override
    public void mqttErrorOccurred(MqttException exception) {
        LOG.log(Level.WARNING, "Erreur MQTT", exception);
    }

    @Override
    public void deliveryComplete(IMqttToken token) {
    }

    @Override
    public void authPacketArrived(int reasonCode, MqttProperties properties) {
    }
}
