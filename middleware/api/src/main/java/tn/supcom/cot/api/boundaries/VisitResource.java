package tn.supcom.cot.api.boundaries;

import jakarta.enterprise.context.RequestScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.DefaultValue;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.MediaType;
import tn.supcom.cot.api.boundaries.Dtos.VisitDto;
import tn.supcom.cot.api.controllers.managers.AccessManager;
import tn.supcom.cot.core.security.Role;
import tn.supcom.cot.core.security.Secured;
import tn.supcom.cot.core.security.Scopes;

import java.util.List;

/** Journal des passages : décisions d'accès, entrées et sorties (durée, montant). */
@Path("/visits")
@RequestScoped
@Produces(MediaType.APPLICATION_JSON)
@Secured(roles = {Role.OPERATOR, Role.ADMIN}, scopes = Scopes.ALERT_MANAGE)
public class VisitResource {

    @Inject
    private AccessManager accessManager;

    @GET
    public List<VisitDto> list(@QueryParam("parkingId") String parkingId,
                               @QueryParam("status") String status,
                               @QueryParam("plate") String plate,
                               @QueryParam("limit") @DefaultValue("50") int limit) {
        return accessManager.list(parkingId, status, plate, limit).stream().map(VisitDto::from).toList();
    }
}
