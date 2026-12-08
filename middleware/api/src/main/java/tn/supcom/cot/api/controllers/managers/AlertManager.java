package tn.supcom.cot.api.controllers.managers;

import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.json.Json;
import jakarta.persistence.EntityNotFoundException;
import tn.supcom.cot.api.boundaries.Dtos.AlertDto;
import jakarta.json.JsonObject;
import tn.supcom.cot.api.controllers.repositories.AlertRepository;
import tn.supcom.cot.api.controllers.repositories.EvidenceRepository;
import tn.supcom.cot.api.entities.Alert;
import tn.supcom.cot.api.entities.Evidence;

import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Comparator;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.logging.Logger;

/** Alertes : réception depuis alerts/<parking>/<type>, consultation et prise en compte par l'opérateur. */
@ApplicationScoped
public class AlertManager {
    private static final Logger LOG = Logger.getLogger(AlertManager.class.getName());
    /** Types acceptés sur MQTT. "unauthorized_access" est levée seulement par le backend (AccessManager). */
    private static final Set<String> TYPES = Set.of("parking_full", "wrong_parking", "plate_refused", "thing_offline");

    @Inject
    private AlertRepository alertRepository;
    @Inject
    private WebSocketManager webSocketManager;
    @Inject
    private EvidenceRepository evidenceRepository;
    @Inject
    private NotificationManager notificationManager;

    /** Image reçue avec une alerte, déjà vérifiée (type, taille, signature). */
    record Photo(String contentType, byte[] data, Instant capturedAt) {}

    /** Message reçu sur alerts/<parkingId>/<type>. */
    public void onAlert(String parkingId, String type, byte[] payload) {
        if (!TYPES.contains(type)) {
            LOG.warning("Type d'alerte hors contrat ignoré : " + type);
            return;
        }
        var json = Json.createReader(new StringReader(new String(payload, StandardCharsets.UTF_8))).readObject();
        Integer slot = json.containsKey("slot") ? json.getInt("slot") : null;
        var message = json.getString("message", json.getString("reason", null));
        raise(parkingId, type, slot, json.getString("plate", null), message, photo(json));
    }

    /**
     * Preuve facultative : {"evidence": {"contentType": "image/jpeg", "data": "<base64>", "capturedAt": "..."}}.
     * Une image refusée n'empêche pas l'alerte : elle est seulement ignorée (et journalisée).
     */
    private static Photo photo(JsonObject json) {
        if (!json.containsKey("evidence") || json.isNull("evidence")) return null;
        try {
            var e = json.getJsonObject("evidence");
            var data = EvidenceRules.decode(e.getString("contentType", null), e.getString("data", null));
            Instant captured;
            try {
                captured = e.containsKey("capturedAt") ? Instant.parse(e.getString("capturedAt")) : Instant.now();
            } catch (DateTimeParseException ex) {
                captured = Instant.now();
            }
            return new Photo(e.getString("contentType"), data, captured);
        } catch (IllegalArgumentException | ClassCastException ex) {
            LOG.warning("Preuve ignorée : " + ex.getMessage());
            return null;
        }
    }

    /** Crée, enregistre et diffuse une alerte (utilisable aussi par le backend lui-même). */
    public Alert raise(String parkingId, String type, Integer slot, String plate, String message) {
        return raise(parkingId, type, slot, plate, message, null);
    }

    Alert raise(String parkingId, String type, Integer slot, String plate, String message, Photo photo) {
        var alert = Alert.of(parkingId, type);
        alert.setSlot(slot);
        alert.setPlate(plate);
        alert.setMessage(message);
        if (photo != null) {
            var evidence = new Evidence();
            evidence.setId(alert.getId());
            evidence.setContentType(photo.contentType());
            evidence.setData(photo.data());
            evidence.setSha256(EvidenceRules.sha256(photo.data()));
            evidence.setCapturedAt(photo.capturedAt());
            evidence.setReceivedAt(Instant.now());
            evidenceRepository.save(evidence);
            alert.setEvidenceSha256(evidence.getSha256());
            alert.setEvidenceCapturedAt(evidence.getCapturedAt());
        }
        alertRepository.save(alert);
        webSocketManager.broadcast("alert_created", AlertDto.from(alert), WebSocketManager.ADMIN);
        notificationManager.onAlert(alert);
        return alert;
    }

    public Alert get(String alertId) {
        return alertRepository.findById(alertId)
                .orElseThrow(() -> new EntityNotFoundException("Alerte introuvable : " + alertId));
    }

    public Optional<Evidence> evidence(String alertId) {
        return evidenceRepository.findById(alertId);
    }

    public List<Alert> list(String parkingId, String status, int limit) {
        return alertRepository.findAll().stream()
                .filter(a -> parkingId == null || parkingId.equals(a.getParkingId()))
                .filter(a -> status == null || status.equals(a.getStatus()))
                .sorted(Comparator.comparing(Alert::getCreatedAt).reversed())
                .limit(Math.max(1, Math.min(limit, 200)))
                .toList();
    }

    public Alert acknowledge(String alertId) {
        var alert = alertRepository.findById(alertId)
                .orElseThrow(() -> new EntityNotFoundException("Alerte introuvable : " + alertId));
        if (Alert.OPEN.equals(alert.getStatus())) {
            alert.setStatus(Alert.ACKNOWLEDGED);
            alert.setAcknowledgedAt(Instant.now());
            alertRepository.save(Versions.bump(alert));
        }
        return alert;
    }
}
