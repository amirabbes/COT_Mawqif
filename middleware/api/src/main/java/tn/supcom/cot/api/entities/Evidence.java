package tn.supcom.cot.api.entities;

import jakarta.nosql.Column;
import jakarta.nosql.Entity;
import tn.supcom.cot.core.entities.NosqlEntity;

import java.time.Instant;

/**
 * Preuve horodatée d'une alerte : image de la caméra intérieure (JPEG ou PNG), avec son empreinte SHA-256 calculée à la
 * réception. L'identifiant est celui de l'alerte. L'empreinte, recopiée dans l'alerte, permet de vérifier plus tard que
 * l'image n'a pas été modifiée.
 */
@Entity("evidences")
public class Evidence extends NosqlEntity {

    @Column private String contentType;
    @Column private byte[] data;
    @Column private String sha256;
    @Column private Instant capturedAt;
    @Column private Instant receivedAt;

    public String getAlertId() { return getId(); }
    public String getContentType() { return contentType; }
    public void setContentType(String contentType) { this.contentType = contentType; }
    public byte[] getData() { return data; }
    public void setData(byte[] data) { this.data = data; }
    public String getSha256() { return sha256; }
    public void setSha256(String sha256) { this.sha256 = sha256; }
    public Instant getCapturedAt() { return capturedAt; }
    public void setCapturedAt(Instant capturedAt) { this.capturedAt = capturedAt; }
    public Instant getReceivedAt() { return receivedAt; }
    public void setReceivedAt(Instant receivedAt) { this.receivedAt = receivedAt; }
}
