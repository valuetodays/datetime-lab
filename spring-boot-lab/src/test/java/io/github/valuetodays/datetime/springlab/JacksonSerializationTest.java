package io.github.valuetodays.datetime.springlab;

import org.junit.jupiter.api.Test;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.springlab.LabFixtures.*;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.core.JsonProcessingException;
import java.math.BigDecimal;
import java.sql.Timestamp;
import java.util.*;

@SpringBootTest
class JacksonSerializationTest {
    @Autowired ObjectMapper contract;

    private static String json(ObjectMapper mapper, Object value) {
        try {
            return mapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new AssertionError(e);
        }
    }

    private static void observe(ObjectMapper mapper, String label, Map<String, Object> samples) {
        control("A17", label + ".zone", mapper.getSerializationConfig().getTimeZone().getID());
        for (SerializationFeature feature : List.of(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS,
                SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS,
                SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE,
                SerializationFeature.WRITE_DATES_WITH_ZONE_ID)) {
            control("A17", label + "." + feature.name(), mapper.isEnabled(feature));
        }
        samples.forEach((key, value) -> control("A17", label + "." + key, json(mapper, value)));
    }

    private static Map<String, Object> samples() {
        Map<String, Object> values = new LinkedHashMap<>();
        values.put("instant", TN);
        values.put("date", Date.from(TN));
        values.put("timestamp", Timestamp.from(TN));
        values.put("localDateTime", LOCAL);
        values.put("localDate", LOCAL.toLocalDate());
        values.put("localTime", LOCAL.toLocalTime());
        values.put("offsetDateTime", TN.atOffset(ZoneOffset.ofHours(8)));
        values.put("zonedDateTime", TN.atZone(BUSINESS));
        return values;
    }

    @Test
    void a17_bootDefaultsAndIndependentVariants() {
        withDefaultMapper(mapper -> {
            var values = samples();
            observe(mapper, "default", values);
            observe(mapper.copy().setTimeZone(TimeZone.getTimeZone("UTC")), "utcContext", values);
            observe(mapper.copy().setTimeZone(TimeZone.getTimeZone("Asia/Shanghai")), "shanghaiContext", values);
            observe(mapper.copy().setTimeZone(TimeZone.getTimeZone("America/New_York")), "newYorkContext", values);
            ObjectMapper numeric = mapper.copy().enable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
            observe(numeric, "numeric", values);
            ObjectMapper nanos = numeric.copy().enable(SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS);
            assertEquals(0, new BigDecimal("1798738200.123456789").compareTo(new BigDecimal(json(nanos, TN))));
            ObjectMapper millis = nanos.copy().disable(SerializationFeature.WRITE_DATE_TIMESTAMPS_AS_NANOSECONDS);
            assertEquals("1798738200123", json(millis, TN));
            control("A17", "numericNanos.instant", json(nanos, TN));
            control("A17", "numericMillis.instant", json(millis, TN));
            observe(mapper.copy().enable(SerializationFeature.WRITE_DATES_WITH_ZONE_ID), "zoneIdEnabled", values);
            observe(mapper.copy().disable(SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE), "contextZoneDisabled", values);
        });
    }

    @Test
    void a17_explicitContract() throws Exception {
        assertFalse(contract.isEnabled(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS));
        assertFalse(contract.isEnabled(SerializationFeature.WRITE_DATES_WITH_CONTEXT_TIME_ZONE));
        assertTrue(contract.isEnabled(SerializationFeature.WRITE_DATES_WITH_ZONE_ID));
        assertEquals("UTC", contract.getSerializationConfig().getTimeZone().getID());
        var values = samples();
        for (var entry : values.entrySet()) {
            JsonNode node = contract.readTree(json(contract, entry.getValue()));
            assertTrue(node.isTextual(), entry.getKey());
            String value = node.asText();
            switch (entry.getKey()) {
                case "instant" -> assertEquals(TN.toString(), value);
                case "localDateTime" -> assertEquals(LOCAL, LocalDateTime.parse(value));
                case "localDate" -> assertEquals("2027-01-01", value);
                case "localTime" -> assertEquals(LOCAL.toLocalTime(), LocalTime.parse(value));
                case "offsetDateTime" -> assertEquals(OffsetDateTime.parse(OFFSET), OffsetDateTime.parse(value));
                case "zonedDateTime" -> assertEquals(ZonedDateTime.parse(ZONED), ZonedDateTime.parse(value));
                case "date", "timestamp" -> {
                    assertEquals(MILLIS, OffsetDateTime.parse(value).toInstant());
                    // Legacy types are observed separately from the event contract.
                    control("A17", "contract." + entry.getKey(), value);
                    continue;
                }
                default -> fail("Unexpected sample");
            }
            result("A17", entry.getKey(), value);
        }
    }
}
