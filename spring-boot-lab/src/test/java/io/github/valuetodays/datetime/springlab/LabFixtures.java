package io.github.valuetodays.datetime.springlab;

import java.time.*;
import java.util.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.jackson.JacksonAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

final class LabFixtures {
    static final Instant T0 = Instant.parse("2026-12-31T17:30:00Z");
    static final Instant TN = Instant.parse("2026-12-31T17:30:00.123456789Z");
    static final Instant MILLIS = Instant.parse("2026-12-31T17:30:00.123Z");
    static final ZoneId BUSINESS = ZoneId.of("Asia/Shanghai");
    static final LocalDateTime LOCAL = LocalDateTime.parse("2027-01-01T01:30:00.123456789");
    static final String OFFSET = "2027-01-01T01:30:00.123456789+08:00";
    static final String ZONED = OFFSET + "[Asia/Shanghai]";
    static final String CRON = "0 0 9 * * *";
    static final Instant SHANGHAI_NEXT = Instant.parse("2027-01-01T01:00:00Z");
    static final Instant UTC_NEXT = Instant.parse("2027-01-01T09:00:00Z");
    static final Map<String, Instant> DEFAULT_NEXT = Map.of(
            "UTC", UTC_NEXT, "Asia/Shanghai", SHANGHAI_NEXT,
            "America/New_York", Instant.parse("2027-01-01T14:00:00Z"),
            "Europe/London", UTC_NEXT,
            "Asia/Kolkata", Instant.parse("2027-01-01T03:30:00Z"));
    static final Map<String, LocalDateTime> DEFAULT_LOCAL = Map.of(
            "UTC", LocalDateTime.parse("2026-12-31T17:30:00"),
            "Asia/Shanghai", LocalDateTime.parse("2027-01-01T01:30:00"),
            "America/New_York", LocalDateTime.parse("2026-12-31T12:30:00"),
            "Europe/London", LocalDateTime.parse("2026-12-31T17:30:00"),
            "Asia/Kolkata", LocalDateTime.parse("2026-12-31T23:00:00"));

    static void result(String id, String key, Object val) {
        System.out.printf(Locale.ROOT, "[%s] RESULT %s=%s%n", id, key, val);
    }
    static void control(String id, String key, Object val) {
        System.out.printf(Locale.ROOT, "[%s] CONTROL %s=%s%n", id, key, val);
    }
    static void withDefaultMapper(java.util.function.Consumer<ObjectMapper> action) {
        new ApplicationContextRunner()
                .withConfiguration(AutoConfigurations.of(JacksonAutoConfiguration.class))
                .run(context -> action.accept(context.getBean(ObjectMapper.class)));
    }
}
