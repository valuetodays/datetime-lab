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

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.context.TestComponent;
import org.springframework.context.annotation.Bean;
import org.springframework.web.bind.annotation.*;
import java.util.Map;

@SpringBootTest
@AutoConfigureMockMvc
@Import({FixedTimeTestConfiguration.class, RestTimeResponseTest.NegativeControlConfiguration.class})
class RestTimeResponseTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    @Test
    void a20_orderResponse() throws Exception {
        String json = mvc.perform(get("/lab/time/order")).andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andReturn().getResponse().getContentAsString();
        JsonNode body = mapper.readTree(json);
        Map<String, String> expected = Map.of(
                "orderId", "ORDER-001", "createdAt", "2026-12-31T17:30:00Z",
                "expiredAt", "2026-12-31T18:00:00Z", "businessDate", "2027-01-01",
                "businessZone", "Asia/Shanghai", "reportStart", "2026-12-31T16:00:00Z",
                "reportEndExclusive", "2027-01-01T16:00:00Z");
        for (String key : expected.keySet().stream().sorted().toList()) {
            assertTrue(body.path(key).isTextual());
            assertEquals(expected.get(key), body.path(key).asText());
            result("A20", key, body.path(key).asText());
        }
    }

    @Test
    void a20_nanoAndNegativeResponse() throws Exception {
        String json = mvc.perform(post("/lab/time/event").contentType(MediaType.APPLICATION_JSON)
                .content("{\"eventAt\":\"" + TN + "\"}")).andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        String actual = mapper.readTree(json).path("eventAt").asText();
        assertEquals(TN.toString(), actual);
        result("A20", "nanoEvent", actual);
        String bad = mvc.perform(get("/lab/control/wrong-event")).andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        String wrong = mapper.readTree(bad).path("eventAt").asText();
        LocalDateTime parsed = LocalDateTime.parse(wrong);
        LocalDateTime expected = DEFAULT_LOCAL.get(ZoneId.systemDefault().getId());
        if (expected != null) {
            assertEquals(expected, parsed);
        }
        assertThrows(DateTimeException.class, () -> Instant.parse(wrong));
        control("A20", "defaultLocalEvent", wrong);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class NegativeControlConfiguration {
        @Bean
        WrongTimeController wrongTimeController(Clock clock) {
            return new WrongTimeController(clock);
        }
    }

    @TestComponent
    @RestController
    static class WrongTimeController {
        private final Clock clock;
        WrongTimeController(Clock clock) { this.clock = clock; }

        @GetMapping("/lab/control/wrong-event")
        Map<String, LocalDateTime> wrong() {
            return Map.of("eventAt", LocalDateTime.ofInstant(clock.instant(), ZoneId.systemDefault()));
        }
    }
}
