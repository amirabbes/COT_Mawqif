package tn.supcom.cot.api.controllers.managers;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;

/**
 * Règles d'acceptation d'une preuve (image jointe à une alerte), sans dépendance : testées avec JUnit.
 * Seuls JPEG et PNG sont acceptés, vérifiés par leur signature (pas de SVG : il peut contenir du script),
 * au plus 512 Kio une fois décodés.
 */
public final class EvidenceRules {
    public static final int MAX_BYTES = 512 * 1024;
    private static final Map<String, byte[]> SIGNATURES = Map.of(
            "image/jpeg", new byte[]{(byte) 0xFF, (byte) 0xD8, (byte) 0xFF},
            "image/png", new byte[]{(byte) 0x89, 'P', 'N', 'G', 0x0D, 0x0A, 0x1A, 0x0A});

    private EvidenceRules() {}

    /** Image décodée, ou exception (IllegalArgumentException) avec la raison du refus. */
    public static byte[] decode(String contentType, String base64) {
        var signature = SIGNATURES.get(contentType);
        if (signature == null) throw new IllegalArgumentException("type d'image refusé : " + contentType);
        if (base64 == null || base64.length() > MAX_BYTES * 4 / 3 + 4) throw new IllegalArgumentException("image absente ou trop grande");
        byte[] data;
        try {
            data = Base64.getDecoder().decode(base64);
        } catch (IllegalArgumentException e) {
            throw new IllegalArgumentException("image mal encodée (base64)");
        }
        if (data.length > MAX_BYTES) throw new IllegalArgumentException("image trop grande");
        if (data.length < signature.length || !Arrays.equals(Arrays.copyOf(data, signature.length), signature)) {
            throw new IllegalArgumentException("le contenu ne correspond pas au type " + contentType);
        }
        return data;
    }

    public static String sha256(byte[] data) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(data));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
