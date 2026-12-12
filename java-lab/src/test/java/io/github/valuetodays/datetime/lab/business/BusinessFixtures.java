package io.github.valuetodays.datetime.lab.business;

import java.time.*;
import java.util.Map;
import java.util.Locale;

final class BusinessFixtures {
    static final Instant T0 = Instant.parse("2026-12-31T17:30:00Z");
    static final Instant NANO = Instant.parse("2026-12-31T17:30:00.123456789Z");
    static final Instant PAYMENT = Instant.parse("2026-12-31T17:45:00Z");
    static final Instant DEADLINE = Instant.parse("2026-12-31T18:00:00Z");
    static final ZoneId BUSINESS = ZoneId.of("Asia/Shanghai");
    static final Duration VALIDITY = Duration.ofMinutes(30);
    static final String ID = "ORDER-001";
    static final Map<String, String> BAD_CREATION = Map.of(
            "UTC", "2026-12-31T17:30:00Z",
            "Asia/Shanghai", "2027-01-01T01:30:00Z",
            "America/New_York", "2026-12-31T12:30:00Z",
            "Europe/London", "2026-12-31T17:30:00Z",
            "Asia/Kolkata", "2026-12-31T23:00:00Z");
    static final Map<String, String> BAD_APPOINTMENT = Map.of(
            "UTC", "2027-01-01T09:00:00Z",
            "Asia/Shanghai", "2027-01-01T01:00:00Z",
            "America/New_York", "2027-01-01T14:00:00Z",
            "Europe/London", "2027-01-01T09:00:00Z",
            "Asia/Kolkata", "2027-01-01T03:30:00Z");

    private BusinessFixtures() {}

    static Clock clock(Instant instant, ZoneId zone) {
        return Clock.fixed(instant, zone);
    }

    static OrderTimeService orders(Instant instant, ZoneId clockZone) {
        return new OrderTimeService(clock(instant, clockZone), BUSINESS, VALIDITY);
    }

    static Order order() {
        return orders(T0, ZoneOffset.UTC).create(ID);
    }

    static BusinessCalendar calendar(ZoneId clockZone) {
        return new BusinessCalendar(clock(T0, clockZone), BUSINESS);
    }

    static void result(String id, String key, Object value) {
        System.out.printf(Locale.ROOT, "[%s] RESULT %s=%s%n", id, key, value);
    }

    static void control(String id, String key, Object value) {
        System.out.printf(Locale.ROOT, "[%s] CONTROL %s=%s%n", id, key, value);
    }
}
