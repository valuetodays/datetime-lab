package io.github.valuetodays.datetime.springlab;

import org.junit.jupiter.api.Test;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.springlab.LabFixtures.*;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.core.JsonProcessingException;
import java.sql.Timestamp;
import java.util.*;

@SpringBootTest
class JacksonDeserializationTest {
    @Autowired ObjectMapper contract;

    private static String quoted(String value) {
        return "\"" + value + "\"";
    }

    private static <T> T read(ObjectMapper mapper, String value, Class<T> type) {
        try {
            return mapper.readValue(quoted(value), type);
        } catch (JsonProcessingException e) {
            throw new AssertionError(e);
        }
    }

    private static void observeRead(ObjectMapper mapper, String label) {
        control("A18", label + ".zone", mapper.getDeserializationConfig().getTimeZone().getID());
        control("A18", label + ".adjust", mapper.isEnabled(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE));
        control("A18", label + ".readNanos", mapper.isEnabled(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS));
        OffsetDateTime offset = read(mapper, OFFSET, OffsetDateTime.class);
        ZonedDateTime zoned = read(mapper, ZONED, ZonedDateTime.class);
        assertEquals(TN, offset.toInstant());
        assertEquals(TN, zoned.toInstant());
        control("A18", label + ".offset", offset);
        control("A18", label + ".zoned", zoned);
    }

    @Test
    void a18_defaultAndVariants() {
        withDefaultMapper(mapper -> {
            observeRead(mapper, "default");
            observeRead(mapper.copy().setTimeZone(TimeZone.getTimeZone("Asia/Shanghai")), "shanghaiContext");
            observeRead(mapper.copy().setTimeZone(TimeZone.getTimeZone("America/New_York")), "newYorkContext");
            observeRead(mapper.copy().disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE), "noAdjust");
            control("A18", "default.instant", read(mapper, TN.toString(), Instant.class));
            control("A18", "default.localDateTime", read(mapper, LOCAL.toString(), LocalDateTime.class));
            control("A18", "default.localDate", read(mapper, "2027-01-01", LocalDate.class));
            control("A18", "default.dateMillis", read(mapper, MILLIS.toString(), Date.class).getTime());
            control("A18", "default.timestampMillis", read(mapper, MILLIS.toString(), Timestamp.class).getTime());
            for (String invalid : List.of("2027-01-01T01:30:00", "2027-02-30T00:00:00Z", "not-a-time")) {
                try {
                    control("A18", "nativeInstantInput." + invalid, mapper.readValue(quoted(invalid), Instant.class));
                } catch (JsonProcessingException e) {
                    control("A18", "nativeInstantInput." + invalid, "REJECTED:" + e.getClass().getSimpleName());
                }
            }
            try {
                control("A18", "nativeInvalidZone", mapper.readValue(quoted(OFFSET + "[Invalid/Zone]"), ZonedDateTime.class));
            } catch (JsonProcessingException e) {
                control("A18", "nativeInvalidZone", "REJECTED:" + e.getClass().getSimpleName());
            }
        });
    }

    @Test
    void a18_explicitContractRoundTrip() throws Exception {
        assertFalse(contract.isEnabled(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE));
        Instant instant = read(contract, TN.toString(), Instant.class);
        OffsetDateTime offset = read(contract, OFFSET, OffsetDateTime.class);
        ZonedDateTime zoned = read(contract, ZONED, ZonedDateTime.class);
        LocalDateTime local = read(contract, LOCAL.toString(), LocalDateTime.class);
        LocalDate date = read(contract, "2027-01-01", LocalDate.class);
        LocalTime time = read(contract, LOCAL.toLocalTime().toString(), LocalTime.class);
        Date legacy = read(contract, MILLIS.toString(), Date.class);
        Timestamp timestamp = read(contract, MILLIS.toString(), Timestamp.class);
        assertEquals(TN, instant);
        assertEquals(OffsetDateTime.parse(OFFSET), offset);
        assertEquals(ZonedDateTime.parse(ZONED), zoned);
        assertEquals(LOCAL, local);
        assertEquals(LocalDate.parse("2027-01-01"), date);
        assertEquals(LOCAL.toLocalTime(), time);
        assertEquals(MILLIS, legacy.toInstant());
        assertEquals(MILLIS, timestamp.toInstant());
        assertEquals(TN, contract.readValue(contract.writeValueAsString(instant), Instant.class));
        assertEquals(offset, contract.readValue(contract.writeValueAsString(offset), OffsetDateTime.class));
        assertEquals(zoned, contract.readValue(contract.writeValueAsString(zoned), ZonedDateTime.class));
        result("A18", "instant", instant);
        result("A18", "offset", offset);
        result("A18", "zoned", zoned);
        result("A18", "localDateTime", local);
        result("A18", "localDate", date);
        result("A18", "localTime", time);
        result("A18", "legacyDateInstant", legacy.toInstant());
        result("A18", "legacyTimestampInstant", timestamp.toInstant());
    }

    @Test
    void a18_numericUnits() throws Exception {
        ObjectMapper seconds = contract.copy().enable(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS);
        ObjectMapper millis = seconds.copy().disable(DeserializationFeature.READ_DATE_TIMESTAMPS_AS_NANOSECONDS);
        Instant fromSeconds = seconds.readValue("1798738200", Instant.class);
        Instant fromDecimal = seconds.readValue("1798738200.123456789", Instant.class);
        Instant fromMillis = millis.readValue("1798738200123", Instant.class);
        assertEquals(T0, fromSeconds);
        assertEquals(TN, fromDecimal);
        assertEquals(MILLIS, fromMillis);
        result("A18", "seconds", fromSeconds);
        result("A18", "decimalSeconds", fromDecimal);
        result("A18", "milliseconds", fromMillis);
    }
}
