package tn.supcom.cot.api.boundaries;

import jakarta.enterprise.context.RequestScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.BadRequestException;
import jakarta.ws.rs.Consumes;
import jakarta.ws.rs.DefaultValue;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.PathParam;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import org.eclipse.paho.mqttv5.common.MqttException;
import tn.supcom.cot.api.boundaries.Dtos.CommandDto;
import tn.supcom.cot.api.boundaries.Dtos.OpenBarrierRequest;
import tn.supcom.cot.api.boundaries.Dtos.ParkingDto;
import tn.supcom.cot.api.boundaries.Dtos.SlotDto;
import tn.supcom.cot.api.boundaries.Dtos.StatsDto;
import tn.supcom.cot.api.boundaries.Dtos.ForecastDto;
import tn.supcom.cot.api.controllers.managers.CommandManager;
import tn.supcom.cot.api.controllers.managers.ParkingManager;
import tn.supcom.cot.api.controllers.managers.StatsManager;
import tn.supcom.cot.core.security.Role;
import tn.supcom.cot.core.security.Secured;
import tn.supcom.cot.core.security.Scopes;

import java.util.List;

@Path("/parkings")
@RequestScoped
@Produces(MediaType.APPLICATION_JSON)
public class ParkingResource {

    @Inject
    private ParkingManager parkingManager;
    @Inject
    private CommandManager commandManager;
    @Inject
    private StatsManager statsManager;

    @GET
    public List<ParkingDto> list() {
        return parkingManager.list().stream().map(ParkingDto::from).toList();
    }

    @GET
    @Path("/{parkingId}")
    public Response get(@PathParam("parkingId") String parkingId) {
        var parking = parkingManager.find(parkingId);
        return Response.ok(ParkingDto.from(parking)).tag(parking.tag()).build();
    }

    @GET
    @Path("/{parkingId}/slots")
    public List<SlotDto> slots(@PathParam("parkingId") String parkingId, @QueryParam("state") String state) {
        return parkingManager.slotsOf(parkingId, state).stream().map(SlotDto::from).toList();
    }

    /** KPI des {@code hours} dernières heures (24 par défaut) : flux, durée moyenne, rotation, recettes, incidents. */
    @GET
    @Path("/{parkingId}/stats")
    @Secured(roles = {Role.OPERATOR, Role.ADMIN}, scopes = Scopes.ALERT_MANAGE)
    public StatsDto stats(@PathParam("parkingId") String parkingId,
                          @QueryParam("hours") @DefaultValue("24") int hours) {
        return StatsDto.from(parkingManager.find(parkingId), statsManager.kpis(parkingId, hours));
    }

    /** Occupation des 24 dernières heures et prévision pour les {@code hours} prochaines (4 par défaut). */
    @GET
    @Path("/{parkingId}/forecast")
    @Secured(roles = {Role.OPERATOR, Role.ADMIN}, scopes = Scopes.ALERT_MANAGE)
    public ForecastDto forecast(@PathParam("parkingId") String parkingId,
                                @QueryParam("hours") @DefaultValue("4") int hours) {
        return ForecastDto.from(parkingId, statsManager.forecast(parkingId, hours));
    }

    /** Ouverture manuelle : réponse 202, le résultat arrive par WebSocket (command_ack). */
    @POST
    @Path("/{parkingId}/barrier/open")
    @Secured(roles = {Role.OPERATOR, Role.ADMIN}, scopes = Scopes.BARRIER_OPEN)
    @Consumes(MediaType.APPLICATION_JSON)
    public Response openBarrier(@PathParam("parkingId") String parkingId, OpenBarrierRequest request)
            throws MqttException {
        if (request == null || request.reason() == null || request.reason().trim().length() < 3
                || request.reason().length() > 200) {
            throw new BadRequestException("Le champ 'reason' est obligatoire (3 à 200 caractères).");
        }
        var command = commandManager.openBarrier(parkingId, request.reason().trim());
        return Response.accepted(CommandDto.from(command)).build();
    }
}
