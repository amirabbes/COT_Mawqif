package tn.supcom.cot.api.boundaries;

import jakarta.enterprise.context.RequestScoped;
import jakarta.inject.Inject;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.PathParam;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.Context;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.core.UriInfo;
import org.eclipse.microprofile.config.ConfigProvider;
import tn.supcom.cot.api.boundaries.Dtos.ThingDto;
import tn.supcom.cot.api.controllers.managers.ThingDescriptions;
import tn.supcom.cot.api.controllers.managers.ThingManager;
import tn.supcom.cot.core.security.Role;
import tn.supcom.cot.core.security.Secured;
import tn.supcom.cot.core.security.Scopes;

import java.util.List;
import java.util.Map;

@Path("/things")
@RequestScoped
@Produces(MediaType.APPLICATION_JSON)
@Secured(roles = {Role.OPERATOR, Role.ADMIN}, scopes = Scopes.THING_READ)
public class ThingResource {

    /** Broker annoncé dans les Thing Descriptions (adresse vue par les objets, pas celle du backend). */
    private static final String MQTT_HREF = ConfigProvider.getConfig()
            .getOptionalValue("wot.mqtt.href", String.class).orElse("mqtts://localhost:1882");
    /** Serveur CoAPS de la passerelle annoncé pour les capteurs (vide : pas de formulaire CoAP). */
    private static final String COAP_HREF = ConfigProvider.getConfig()
            .getOptionalValue("wot.coap.href", String.class).orElse(null);
    /** Adresse publique de l'API (derrière un proxy HTTPS) ; par défaut celle de la requête. */
    private static final String API_BASE = ConfigProvider.getConfig()
            .getOptionalValue("wot.api.base", String.class).orElse(null);

    @Inject
    private ThingManager thingManager;

    @Context
    private UriInfo uriInfo;

    @GET
    public List<ThingDto> list(@QueryParam("parkingId") String parkingId, @QueryParam("state") String state) {
        return thingManager.list(parkingId, state).stream().map(ThingDto::from).toList();
    }

    /** Web of Things : annuaire des Thing Descriptions (mêmes filtres que GET /things). */
    @GET
    @Path("/descriptions")
    @Produces({ThingDescriptions.MEDIA_TYPE, MediaType.APPLICATION_JSON})
    public List<Map<String, Object>> descriptions(@QueryParam("parkingId") String parkingId,
                                                  @QueryParam("state") String state) {
        var wot = wot();
        return thingManager.list(parkingId, state).stream().map(wot::describe).toList();
    }

    @GET
    @Path("/{thingId}")
    public Response get(@PathParam("thingId") String thingId) {
        var thing = thingManager.find(thingId);
        return Response.ok(ThingDto.from(thing)).tag(thing.tag()).build();
    }

    /** Web of Things : Thing Description W3C (TD 1.1) de l'objet. */
    @GET
    @Path("/{thingId}/td")
    @Produces({ThingDescriptions.MEDIA_TYPE, MediaType.APPLICATION_JSON})
    public Map<String, Object> description(@PathParam("thingId") String thingId) {
        return wot().describe(thingManager.find(thingId));
    }

    private ThingDescriptions wot() {
        return new ThingDescriptions(API_BASE != null ? API_BASE : uriInfo.getBaseUri().toString(), MQTT_HREF, COAP_HREF);
    }
}
