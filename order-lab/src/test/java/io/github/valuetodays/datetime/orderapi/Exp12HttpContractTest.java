package io.github.valuetodays.datetime.orderapi;

import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.time.Instant;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class Exp12HttpContractTest {
    private ObjectMapper mapper() {
        return new ObjectMapper()
                .registerModule(new JavaTimeModule())
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    }

    @Test
    void paymentDtoKeepsTheOriginalJsonString() throws Exception {
        String original = "2027-01-01T01:45:00.654321000+08:00";
        PaymentRequest request = mapper().readValue(
                "{\"paidAt\":\"" + original + "\"}", PaymentRequest.class);
        assertEquals(original, request.paidAt());
    }

    @Test
    void responseContainsOriginalTextAndNormalizedInstantSeparately() throws Exception {
        String original = "2026-12-31T17:45:00.654321+00:00";
        OrderApiResponse response = new OrderApiResponse(
                "EXP12-HTTP-001",
                Instant.parse("2026-12-31T17:30:00.123456Z"),
                Instant.parse("2026-12-31T18:00:00.123456Z"),
                original,
                Instant.parse("2026-12-31T17:45:00.654321Z"),
                LocalDate.of(2027, 1, 1),
                "Asia/Shanghai");

        String json = mapper().writeValueAsString(response);

        assertTrue(json.contains("\"paidAt\":\"" + original + "\""));
        assertTrue(json.contains("\"paidAtInstant\":\"2026-12-31T17:45:00.654321Z\""));
        assertTrue(json.contains("\"createdAt\":\"2026-12-31T17:30:00.123456Z\""));
        assertTrue(json.contains("\"settlementDate\":\"2027-01-01\""));
    }

    @Test
    void instantIsSerializedAsStringNotNumericTimestamp() throws JsonProcessingException {
        String json = mapper().writeValueAsString(
                Instant.parse("2026-12-31T17:30:00.123456Z"));
        assertEquals("\"2026-12-31T17:30:00.123456Z\"", json);
    }
}
