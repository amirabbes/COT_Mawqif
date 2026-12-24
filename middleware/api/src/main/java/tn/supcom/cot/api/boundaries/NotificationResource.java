package tn.supcom.cot.api.boundaries;

import jakarta.enterprise.context.RequestScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.DefaultValue;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.NotAuthorizedException;
import jakarta.ws.rs.NotFoundException;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.PathParam;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.Context;
import jakarta.ws.rs.core.HttpHeaders;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import tn.supcom.cot.api.boundaries.Dtos.NotificationDto;
import tn.supcom.cot.api.controllers.managers.AlertManager;
import tn.supcom.cot.api.controllers.managers.NotificationManager;
import tn.supcom.cot.core.security.Role;
import tn.supcom.cot.core.security.Secured;
import tn.supcom.cot.core.security.Scopes;
import tn.supcom.cot.core.security.TokenVerifier;

import java.util.List;

/** Notifications de l'automobiliste connecté (seulement les siennes). */
@Path("/notifications")
@RequestScoped
@Produces(MediaType.APPLICATION_JSON)
@Secured(roles = {Role.DRIVER, Role.OPERATOR, Role.ADMIN}, scopes = Scopes.RESERVATION_WRITE)
public class NotificationResource {

    @Inject
    private NotificationManager notifications;
    @Inject
    private AlertManager alerts;
    @Inject
    private TokenVerifier iam;

    @GET
    public List<NotificationDto> list(@Context HttpHeaders headers, @QueryParam("limit") @DefaultValue("30") int limit) {
        return notifications.list(owner(headers), limit).stream().map(NotificationDto::from).toList();
    }

    @POST
    @Path("/{id}/read")
    public NotificationDto read(@Context HttpHeaders headers, @PathParam("id") String id) {
        return NotificationDto.from(notifications.markRead(owner(headers), id));
    }

    /** Photo de la preuve liée à la notification (le propriétaire de la notification seulement). */
    @GET
    @Path("/{id}/evidence")
    @Produces({"image/jpeg", "image/png"})
    public Response evidence(@Context HttpHeaders headers, @PathParam("id") String id) {
        var n = notifications.get(owner(headers), id);
        var e = alerts.evidence(n.getAlertId()).orElseThrow(() -> new NotFoundException("Pas de preuve."));
        return EvidenceResponses.of(e);
    }

    private String owner(HttpHeaders headers) {
        var claims = iam.fromAuthorizationHeader(headers.getHeaderString(HttpHeaders.AUTHORIZATION));
        if (claims.isPresent()) return claims.get().subject();
        if (!iam.enabled()) return "anonymous"; // IAM désactivée (débogage), comme ReservationResource
        throw new NotAuthorizedException("Jeton Bearer manquant.", "Bearer");
    }
}
