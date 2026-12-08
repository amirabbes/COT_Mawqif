package tn.supcom.cot.api.boundaries;

import jakarta.enterprise.context.RequestScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.DefaultValue;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.PathParam;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.NotFoundException;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import tn.supcom.cot.api.boundaries.Dtos.AlertDto;
import tn.supcom.cot.api.controllers.managers.AlertManager;
import tn.supcom.cot.core.security.Role;
import tn.supcom.cot.core.security.Secured;
import tn.supcom.cot.core.security.Scopes;

import java.util.List;

@Path("/alerts")
@RequestScoped
@Produces(MediaType.APPLICATION_JSON)
@Secured(roles = {Role.OPERATOR, Role.ADMIN}, scopes = Scopes.ALERT_MANAGE)
public class AlertResource {

    @Inject
    private AlertManager alertManager;

    @GET
    public List<AlertDto> list(@QueryParam("parkingId") String parkingId,
                               @QueryParam("status") String status,
                               @QueryParam("limit") @DefaultValue("50") int limit) {
        return alertManager.list(parkingId, status, limit).stream().map(AlertDto::from).toList();
    }

    @GET
    @Path("/{alertId}")
    public AlertDto get(@PathParam("alertId") String alertId) {
        return AlertDto.from(alertManager.get(alertId));
    }

    /** Photo de la preuve (JPEG ou PNG), avec son empreinte SHA-256 et sa date de prise de vue. */
    @GET
    @Path("/{alertId}/evidence")
    @Produces({"image/jpeg", "image/png"})
    public Response evidence(@PathParam("alertId") String alertId) {
        var e = alertManager.evidence(alertId).orElseThrow(() -> new NotFoundException("Pas de preuve pour cette alerte."));
        return EvidenceResponses.of(e);
    }

    @POST
    @Path("/{alertId}/acknowledge")
    public AlertDto acknowledge(@PathParam("alertId") String alertId) {
        return AlertDto.from(alertManager.acknowledge(alertId));
    }
}
