package tn.supcom.cot.api.boundaries;

import jakarta.ws.rs.core.Response;
import tn.supcom.cot.api.entities.Evidence;

/** Réponse HTTP d'une photo de preuve : jamais mise en cache partagé, jamais interprétée autrement qu'en image. */
final class EvidenceResponses {
    private EvidenceResponses() {}

    static Response of(Evidence e) {
        return Response.ok(e.getData(), e.getContentType())
                .header("Cache-Control", "private, max-age=3600")
                .header("X-Content-Type-Options", "nosniff")
                .header("Content-Security-Policy", "default-src 'none'")
                .header("X-Evidence-SHA256", e.getSha256())
                .header("X-Evidence-Captured-At", e.getCapturedAt() == null ? "" : e.getCapturedAt().toString())
                .build();
    }
}
