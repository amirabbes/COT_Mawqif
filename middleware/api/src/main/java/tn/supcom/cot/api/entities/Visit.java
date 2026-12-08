package tn.supcom.cot.api.entities;

import jakarta.nosql.Column;
import jakarta.nosql.Entity;
import tn.supcom.cot.core.entities.NosqlEntity;
import tn.supcom.cot.core.utilities.UUIDv7;

import java.time.Instant;

/**
 * Un passage d'un véhicule : la décision prise à l'entrée, puis la sortie (durée et montant).
 * Un refus est aussi enregistré (statut "refused") : c'est le journal des décisions d'accès.
 */
@Entity("visits")
public class Visit extends NosqlEntity {

    public static final String INSIDE = "inside";
    public static final String EXITED = "exited";
    public static final String REFUSED = "refused";

    @Column private String parkingId;
    @Column private String plate;
    @Column private String status;
    /** Code de la règle appliquée (voir AccessRules.Decision). */
    @Column private String decision;
    @Column private String message;
    @Column private String reservationId;
    @Column private Instant entryAt;
    @Column private Instant exitAt;
    @Column private Long durationSeconds;
    /** Montant en dinars (TND), calculé à la sortie. */
    @Column private Double amount;

    public static Visit of(String parkingId, String plate, Instant entryAt) {
        var v = new Visit();
        v.setId(UUIDv7.generate().toString());
        v.parkingId = parkingId;
        v.plate = plate;
        v.entryAt = entryAt;
        return v;
    }

    public String getParkingId() { return parkingId; }
    public void setParkingId(String parkingId) { this.parkingId = parkingId; }
    public String getPlate() { return plate; }
    public void setPlate(String plate) { this.plate = plate; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getDecision() { return decision; }
    public void setDecision(String decision) { this.decision = decision; }
    public String getMessage() { return message; }
    public void setMessage(String message) { this.message = message; }
    public String getReservationId() { return reservationId; }
    public void setReservationId(String reservationId) { this.reservationId = reservationId; }
    public Instant getEntryAt() { return entryAt; }
    public void setEntryAt(Instant entryAt) { this.entryAt = entryAt; }
    public Instant getExitAt() { return exitAt; }
    public void setExitAt(Instant exitAt) { this.exitAt = exitAt; }
    public Long getDurationSeconds() { return durationSeconds; }
    public void setDurationSeconds(Long durationSeconds) { this.durationSeconds = durationSeconds; }
    public Double getAmount() { return amount; }
    public void setAmount(Double amount) { this.amount = amount; }
}
