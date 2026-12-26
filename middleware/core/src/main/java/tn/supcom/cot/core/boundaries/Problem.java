package tn.supcom.cot.core.boundaries;

import jakarta.ws.rs.core.Response;

/** Erreur application/problem+json (RFC 9457). */
public record Problem(String type, String title, int status, String detail) {

    public static Response response(int status, String title, String detail) {
        return Response.status(status).type("application/problem+json")
                .entity(new Problem("about:blank", title, status, detail)).build();
    }
}
