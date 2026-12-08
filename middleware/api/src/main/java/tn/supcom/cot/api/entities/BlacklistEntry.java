package tn.supcom.cot.api.entities;

import jakarta.nosql.Column;
import jakarta.nosql.Entity;
import tn.supcom.cot.core.entities.NosqlEntity;

import java.time.Instant;

/** Plaque interdite dans tous les parkings. L'identifiant est la plaque normalisée (ex. "123 TUN 4567"). */
@Entity("blacklist")
public class BlacklistEntry extends NosqlEntity {

    @Column private String reason;
    @Column private String addedBy;
    @Column private Instant createdAt;

    public static BlacklistEntry of(String plate, String reason, String addedBy) {
        var e = new BlacklistEntry();
        e.setId(plate);
        e.reason = reason;
        e.addedBy = addedBy;
        e.createdAt = Instant.now();
        return e;
    }

    public String getPlate() { return getId(); }
    public String getReason() { return reason; }
    public void setReason(String reason) { this.reason = reason; }
    public String getAddedBy() { return addedBy; }
    public void setAddedBy(String addedBy) { this.addedBy = addedBy; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
}
