package tn.supcom.cot.api.entities;

import jakarta.nosql.Column;
import jakarta.nosql.Entity;
import tn.supcom.cot.core.entities.NosqlEntity;
import tn.supcom.cot.core.utilities.UUIDv7;

import java.time.Instant;

/**
 * Notification destinée à un automobiliste : une alerte (mauvais stationnement, entrée refusée...) concerne une plaque
 * qu'il a réservée. Il la lit dans la PWA ; l'assistant IA peut l'expliquer (POST /v1/explain).
 */
@Entity("notifications")
public class Notification extends NosqlEntity {

    @Column private String ownerId;
    @Column private String alertId;
    @Column private String parkingId;
    @Column private String type;
    @Column private String title;
    @Column private String message;
    @Column private String plate;
    @Column private Integer slot;
    @Column private boolean evidence;
    @Column private Instant createdAt;
    @Column private Instant readAt;

    public static Notification of(String ownerId, Alert alert, String title, String message) {
        var n = new Notification();
        n.setId(UUIDv7.generate().toString());
        n.ownerId = ownerId;
        n.alertId = alert.getId();
        n.parkingId = alert.getParkingId();
        n.type = alert.getType();
        n.title = title;
        n.message = message;
        n.plate = alert.getPlate();
        n.slot = alert.getSlot();
        n.evidence = alert.getEvidenceSha256() != null;
        n.createdAt = Instant.now();
        return n;
    }

    public String getOwnerId() { return ownerId; }
    public void setOwnerId(String ownerId) { this.ownerId = ownerId; }
    public String getAlertId() { return alertId; }
    public void setAlertId(String alertId) { this.alertId = alertId; }
    public String getParkingId() { return parkingId; }
    public void setParkingId(String parkingId) { this.parkingId = parkingId; }
    public String getType() { return type; }
    public void setType(String type) { this.type = type; }
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getMessage() { return message; }
    public void setMessage(String message) { this.message = message; }
    public String getPlate() { return plate; }
    public void setPlate(String plate) { this.plate = plate; }
    public Integer getSlot() { return slot; }
    public void setSlot(Integer slot) { this.slot = slot; }
    public boolean isEvidence() { return evidence; }
    public void setEvidence(boolean evidence) { this.evidence = evidence; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
    public Instant getReadAt() { return readAt; }
    public void setReadAt(Instant readAt) { this.readAt = readAt; }
}
