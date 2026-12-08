package tn.supcom.cot.api.boundaries;

import jakarta.enterprise.context.RequestScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.BadRequestException;
import jakarta.ws.rs.Consumes;
import jakarta.ws.rs.DELETE;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.PathParam;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.Context;
import jakarta.ws.rs.core.HttpHeaders;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import tn.supcom.cot.api.boundaries.Dtos.AddBlacklistRequest;
import tn.supcom.cot.api.boundaries.Dtos.BlacklistEntryDto;
import tn.supcom.cot.api.controllers.managers.BlacklistManager;
import tn.supcom.cot.core.security.Role;
import tn.supcom.cot.core.security.Secured;
import tn.supcom.cot.core.security.Scopes;
import tn.supcom.cot.core.security.TokenVerifier;

import java.util.List;

/** Liste noire des plaques (exploitant). La plaque sert d'identifiant ; l'encoder dans l'URL (espaces : %20). */
@Path("/blacklist")
@RequestScoped
@Produces(MediaType.APPLICATION_JSON)
@Secured(roles = {Role.OPERATOR, Role.ADMIN}, scopes = Scopes.ALERT_MANAGE)
public class BlacklistResource {

    @Inject
    private BlacklistManager blacklistManager;
    @Inject
    private TokenVerifier iam;

    @GET
    public List<BlacklistEntryDto> list() {
        return blacklistManager.list().stream().map(BlacklistEntryDto::from).toList();
    }

    @POST
    @Consumes(MediaType.APPLICATION_JSON)
    public Response add(@Context HttpHeaders headers, AddBlacklistRequest request) {
        if (request == null) throw new BadRequestException("Corps obligatoire.");
        var addedBy = iam.fromAuthorizationHeader(headers.getHeaderString(HttpHeaders.AUTHORIZATION))
                .map(c -> c.username()).orElse("anonymous");
        var entry = blacklistManager.add(request.plate(), request.reason(), addedBy);
        return Response.status(Response.Status.CREATED).entity(BlacklistEntryDto.from(entry)).build();
    }

    @DELETE
    @Path("/{plate}")
    public Response remove(@PathParam("plate") String plate) {
        blacklistManager.remove(plate);
        return Response.noContent().build();
    }
}
