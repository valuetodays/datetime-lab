package io.github.valuetodays.datetime.lab;

import java.time.*;
import java.util.Map;

final class TimeFixtures {
    static final Instant FIXED = Instant.parse("2026-12-31T17:30:00.123456789Z");
    static final Instant SUMMER = Instant.parse("2026-07-01T12:00:00Z");
    static final ZoneId BUSINESS = ZoneId.of("Asia/Shanghai");
    static final LocalDateTime BUSINESS_LOCAL = LocalDateTime.parse("2027-01-01T01:30:00.123456789");
    static final long EPOCH_SECOND = 1798738200L;
    static final long EPOCH_MILLI = 1798738200123L;
    static final Map<String, LocalDateTime> WINTER_LOCAL = Map.of(
            "UTC", LocalDateTime.parse("2026-12-31T17:30:00.123456789"),
            "Asia/Shanghai", BUSINESS_LOCAL,
            "America/New_York", LocalDateTime.parse("2026-12-31T12:30:00.123456789"),
            "Europe/London", LocalDateTime.parse("2026-12-31T17:30:00.123456789"),
            "Asia/Kolkata", LocalDateTime.parse("2026-12-31T23:00:00.123456789"));
    static final Map<String, ZoneOffset> WINTER_OFFSETS = Map.of(
            "UTC", ZoneOffset.UTC, "Asia/Shanghai", ZoneOffset.ofHours(8),
            "America/New_York", ZoneOffset.ofHours(-5), "Europe/London", ZoneOffset.UTC,
            "Asia/Kolkata", ZoneOffset.ofHoursMinutes(5, 30));
    static final Map<String, ZoneOffset> SUMMER_OFFSETS = Map.of(
            "UTC", ZoneOffset.UTC, "Asia/Shanghai", ZoneOffset.ofHours(8),
            "America/New_York", ZoneOffset.ofHours(-4), "Europe/London", ZoneOffset.ofHours(1),
            "Asia/Kolkata", ZoneOffset.ofHoursMinutes(5, 30));

    private TimeFixtures() {}

    static ZoneId defaultZone() {
        return ZoneId.systemDefault();
    }

    static Clock defaultClock() {
        return Clock.fixed(FIXED, defaultZone());
    }

    static LocalDateTime expectedDefaultLocal() {
        return WINTER_LOCAL.getOrDefault(defaultZone().getId(), LocalDateTime.ofInstant(FIXED, defaultZone()));
    }

    static ZoneOffset expectedDefaultOffset() {
        return WINTER_OFFSETS.getOrDefault(defaultZone().getId(), defaultZone().getRules().getOffset(FIXED));
    }

    static void observe(String id, String name, Object value) {
        System.out.printf(LocaleHolder.ROOT, "[%s] %-34s = %s%n", id, name, value);
    }

    private static final class LocaleHolder {
        static final java.util.Locale ROOT = java.util.Locale.ROOT;
    }
}
