package tn.supcom.cot.core.boundaries;

import jakarta.json.JsonException;
import jakarta.json.bind.JsonbException;
import jakarta.persistence.EntityNotFoundException;
import jakarta.ws.rs.WebApplicationException;
import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.ext.ExceptionMapper;
import jakarta.ws.rs.ext.Provider;

import java.util.logging.Level;
import java.util.logging.Logger;

/** Toutes les erreurs sortent en application/problem+json (RFC 9457), comme dans openapi.yaml. */
@Provider
public class ProblemExceptionMapper implements ExceptionMapper<Throwable> {
    private static final Logger LOG = Logger.getLogger(ProblemExceptionMapper.class.getName());

    @Override
    public Response toResponse(Throwable e) {
        int status;
        String title;
        if (e instanceof WebApplicationException wae) {
            status = wae.getResponse().getStatus();
            title = Response.Status.fromStatusCode(status) != null
                    ? Response.Status.fromStatusCode(status).getReasonPhrase() : "Error";
        } else if (e instanceof EntityNotFoundException) {
            status = 404;
            title = "Not Found";
        } else if (e instanceof IllegalArgumentException || isMalformedJson(e)) {
            status = 400;
            title = "Bad Request";
        } else {
            LOG.log(Level.SEVERE, "Erreur non prévue", e);
            return Problem.response(500, "Internal Server Error", "Erreur interne.");
        }
        return Problem.response(status, title, e.getMessage());
    }

    /** Corps JSON illisible ou de la mauvaise forme (souvent enveloppé dans une ProcessingException) : 400 et non 500. */
    private static boolean isMalformedJson(Throwable e) {
        for (var cause = e; cause != null; cause = cause.getCause()) {
            if (cause instanceof JsonException || cause instanceof JsonbException) return true;
        }
        return false;
    }
}
