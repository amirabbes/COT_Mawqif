package tn.supcom.cot.api.boundaries;

import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.ext.ExceptionMapper;
import jakarta.ws.rs.ext.Provider;
import org.eclipse.paho.mqttv5.common.MqttException;
import tn.supcom.cot.core.boundaries.Problem;

/** Broker injoignable : 503. Les autres erreurs sont traitées par ProblemExceptionMapper (module core). */
@Provider
public class MqttExceptionMapper implements ExceptionMapper<MqttException> {
    @Override
    public Response toResponse(MqttException e) {
        return Problem.response(503, "Service Unavailable", e.getMessage());
    }
}
