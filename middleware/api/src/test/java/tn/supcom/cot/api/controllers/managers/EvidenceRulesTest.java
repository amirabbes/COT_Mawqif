package tn.supcom.cot.api.controllers.managers;

import org.junit.jupiter.api.Test;
import tn.supcom.cot.api.entities.Alert;

import java.util.Base64;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class EvidenceRulesTest {
    private static final byte[] PNG = {(byte) 0x89, 'P', 'N', 'G', 0x0D, 0x0A, 0x1A, 0x0A, 1, 2, 3};
    private static final byte[] JPEG = {(byte) 0xFF, (byte) 0xD8, (byte) 0xFF, (byte) 0xE0, 0};

    private static String b64(byte[] data) { return Base64.getEncoder().encodeToString(data); }

    @Test
    void acceptsPngAndJpegCheckedBySignature() {
        assertArrayEquals(PNG, EvidenceRules.decode("image/png", b64(PNG)));
        assertArrayEquals(JPEG, EvidenceRules.decode("image/jpeg", b64(JPEG)));
    }

    @Test
    void refusesOtherTypesWrongContentAndOversizedImages() {
        assertThrows(IllegalArgumentException.class, () -> EvidenceRules.decode("image/svg+xml", b64("<svg/>".getBytes())));
        assertThrows(IllegalArgumentException.class, () -> EvidenceRules.decode("image/png", b64(JPEG)));
        assertThrows(IllegalArgumentException.class, () -> EvidenceRules.decode("image/png", "pas du base64 !"));
        var big = new byte[EvidenceRules.MAX_BYTES + 1];
        System.arraycopy(PNG, 0, big, 0, PNG.length);
        assertThrows(IllegalArgumentException.class, () -> EvidenceRules.decode("image/png", b64(big)));
    }

    @Test
    void sha256IsStableHex() {
        assertEquals("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", EvidenceRules.sha256(new byte[0]));
    }

    @Test
    void driverNotificationTextsAreExplicit() {
        var alert = Alert.of("parking-1", "wrong_parking");
        alert.setPlate("123 TUN 4567");
        alert.setSlot(4);
        alert.setMessage("deux places occupées");
        alert.setEvidenceSha256("abc");
        var t = NotificationManager.texts(alert);
        assertEquals("Stationnement à corriger", t[0]);
        assertTrue(t[1].contains("place 4") && t[1].contains("deux places occupées") && t[1].contains("photo horodatée"));
    }
}
