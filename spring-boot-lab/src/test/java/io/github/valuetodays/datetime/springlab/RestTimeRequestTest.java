package io.github.valuetodays.datetime.springlab;

import org.junit.jupiter.api.Test;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.springlab.LabFixtures.*;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.http.MediaType;
import com.fasterxml.jackson.databind.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@Import(FixedTimeTestConfiguration.class)
class RestTimeRequestTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    private JsonNode body(ResultActions actions) throws Exception {
        return mapper.readTree(actions.andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andReturn().getResponse().getContentAsString());
    }

    private String event(ResultActions actions, Instant expected) throws Exception {
        String actual = body(actions).path("eventAt").asText();
        assertEquals(expected.toString(), actual);
        return actual;
    }

    @Test
    void a19_queryPathAndJsonInput() throws Exception {
        String root = "/lab/time";
        result("A19", "queryUtc", event(mvc.perform(get(root + "/event").param("at", T0.toString())), T0));
        result("A19", "queryOffset", event(mvc.perform(get(root + "/event").param("at", "2027-01-01T01:30:00+08:00")), T0));
        result("A19", "jsonOffset", event(mvc.perform(post(root + "/event")
                .contentType(MediaType.APPLICATION_JSON).content("{\"eventAt\":\"" + OFFSET + "\"}")), TN));
        String date = body(mvc.perform(get(root + "/date").param("date", "2027-01-01"))).path("businessDate").asText();
        assertEquals("2027-01-01", date);
        result("A19", "dateQuery", date);
        String pathDate = body(mvc.perform(get(root + "/native/2027-01-01"))).path("businessDate").asText();
        assertEquals("2027-01-01", pathDate);
        control("A19", "nativePathDate", pathDate);
        control("A19", "nativeOffsetQuery", event(mvc.perform(get(root + "/native-event").param("at", OFFSET)), TN));
        control("A19", "nativeOffsetJson", event(mvc.perform(post(root + "/native-event")
                .contentType(MediaType.APPLICATION_JSON).content("{\"eventAt\":\"" + OFFSET + "\"}")), TN));
    }

    @Test
    void a19_appointments() throws Exception {
        for (String zone : new String[]{"Asia/Shanghai", "UTC"}) {
            JsonNode node = body(mvc.perform(post("/lab/time/appointment")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"scheduledLocal\":\"2027-01-01T09:00:00\",\"businessZone\":\"" + zone + "\"}")));
            String actual = node.path("scheduledInstant").asText();
            assertEquals(zone.equals("UTC") ? UTC_NEXT.toString() : SHANGHAI_NEXT.toString(), actual);
            assertEquals(LocalDateTime.parse("2027-01-01T09:00:00"), LocalDateTime.parse(node.path("scheduledLocal").asText()));
            assertEquals(zone, node.path("businessZone").asText());
            if (zone.equals("UTC")) {
                control("A19", "explicitUtcAppointment", actual);
            } else {
                result("A19", "appointmentInstant", actual);
                result("A19", "appointmentLocal", node.path("scheduledLocal").asText());
                result("A19", "appointmentZone", node.path("businessZone").asText());
            }
        }
    }

    private void rejected(String key, ResultActions actions) throws Exception {
        var response = actions.andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_TIME_INPUT"))
                .andReturn().getResponse();
        result("A19", key, response.getStatus() + ":" + mapper.readTree(response.getContentAsString()).path("code").asText());
    }

    @Test
    void a19_invalidInputs() throws Exception {
        rejected("missingOffsetQuery", mvc.perform(get("/lab/time/event").param("at", "2027-01-01T01:30:00")));
        rejected("invalidDateQuery", mvc.perform(get("/lab/time/date").param("date", "2027-02-30")));
        rejected("missingOffsetJson", mvc.perform(post("/lab/time/event").contentType(MediaType.APPLICATION_JSON)
                .content("{\"eventAt\":\"2027-01-01T01:30:00\"}")));
        rejected("invalidEventJson", mvc.perform(post("/lab/time/event").contentType(MediaType.APPLICATION_JSON)
                .content("{\"eventAt\":\"2027-02-30T00:00:00Z\"}")));
        rejected("missingAppointmentZone", mvc.perform(post("/lab/time/appointment").contentType(MediaType.APPLICATION_JSON)
                .content("{\"scheduledLocal\":\"2027-01-01T09:00:00\"}")));
        rejected("invalidAppointmentZone", mvc.perform(post("/lab/time/appointment").contentType(MediaType.APPLICATION_JSON)
                .content("{\"scheduledLocal\":\"2027-01-01T09:00:00\",\"businessZone\":\"Invalid/Zone\"}")));
    }
}
