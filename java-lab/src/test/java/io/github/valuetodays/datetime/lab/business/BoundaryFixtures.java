package io.github.valuetodays.datetime.lab.business;

import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;

/** Shared assertion and output helpers for EXP-04 only. */
final class BoundaryFixtures {
    static final ZoneId SHANGHAI = ZoneId.of("Asia/Shanghai");
    static final ZoneId NEW_YORK = ZoneId.of("America/New_York");
    static final ZoneId KOLKATA = ZoneId.of("Asia/Kolkata");
    static final ZoneId KATHMANDU = ZoneId.of("Asia/Kathmandu");

    private BoundaryFixtures() {}

    static Instant instant(String value) { return Instant.parse(value); }
    static LocalDate date(String value) { return LocalDate.parse(value); }
    static LocalDateTime local(String value) { return LocalDateTime.parse(value); }
    static ZoneOffset offset(String value) { return ZoneOffset.of(value); }

    static BusinessCalendar calendar(String value, ZoneId businessZone) {
        return calendar(instant(value), businessZone, ZoneOffset.UTC);
    }

    static BusinessCalendar calendar(Instant value, ZoneId businessZone, ZoneId clockZone) {
        return new BusinessCalendar(Clock.fixed(value, clockZone), businessZone);
    }

    static OrderTimeService orders(Instant value, ZoneId businessZone, ZoneId clockZone) {
        return new OrderTimeService(Clock.fixed(value, clockZone), businessZone, Duration.ofMinutes(30));
    }

    static void result(String id, String key, Object expected, Object actual) {
        assertEquals(expected, actual, id + " " + key);
        BusinessFixtures.result(id, key, actual);
    }

    static void control(String id, String key, Object expected, Object actual) {
        assertEquals(expected, actual, id + " " + key);
        BusinessFixtures.control(id, key, actual);
    }

    static void verifyRange(TimeRange range, String start, String end, Duration duration) {
        Instant s = instant(start);
        Instant e = instant(end);
        assertEquals(s, range.startInclusive());
        assertEquals(e, range.endExclusive());
        assertEquals(duration, range.duration());
        assertFalse(range.contains(s.minusNanos(1)));
        assertTrue(range.contains(s));
        assertTrue(range.contains(e.minusNanos(1)));
        assertFalse(range.contains(e));
    }

    static void range(String id, String key, TimeRange actual, String start, String end, Duration duration) {
        verifyRange(actual, start, end, duration);
        result(id, key + "Start", instant(start), actual.startInclusive());
        result(id, key + "EndExclusive", instant(end), actual.endExclusive());
        result(id, key + "Duration", duration, actual.duration());
    }

    static void adjacent(TimeRange first, TimeRange second) {
        assertEquals(first.endExclusive(), second.startInclusive());
        Instant boundary = first.endExclusive();
        assertTrue(first.contains(boundary.minusNanos(1)));
        assertFalse(second.contains(boundary.minusNanos(1)));
        assertFalse(first.contains(boundary));
        assertTrue(second.contains(boundary));
    }

    static void expiration(String id, ZoneId zone, String createdText, String deadlineText,
                           String createdLocal, String deadlineLocal,
                           String createdOffset, String deadlineOffset) {
        Instant created = instant(createdText);
        Instant deadline = instant(deadlineText);
        OrderTimeService service = orders(created, zone, ZoneOffset.UTC);
        Order order = service.create("EXP04-" + id);
        assertEquals(order, orders(created, zone, ZoneId.systemDefault()).create(order.orderId()));
        assertEquals(zone, order.businessTimeZone());
        result(id, "createdAt", created, order.createdAt());
        result(id, "expiredAt", deadline, order.expiredAt());
        result(id, "validity", Duration.ofMinutes(30), Duration.between(order.createdAt(), order.expiredAt()));
        ZonedDateTime createdZoned = order.createdAt().atZone(zone);
        ZonedDateTime expiredZoned = order.expiredAt().atZone(zone);
        result(id, "createdLocal", local(createdLocal), createdZoned.toLocalDateTime());
        result(id, "expiredLocal", local(deadlineLocal), expiredZoned.toLocalDateTime());
        result(id, "createdOffset", offset(createdOffset), createdZoned.getOffset());
        result(id, "expiredOffset", offset(deadlineOffset), expiredZoned.getOffset());
        // Exercise the Clock-based public entry point using independent boundary inputs.
        result(id, "beforeDeadline", false, orders(deadline.minusNanos(1), zone, ZoneOffset.UTC).isExpired(order));
        result(id, "atDeadline", true, orders(deadline, zone, ZoneId.systemDefault()).isExpired(order));
        result(id, "afterDeadline", true, orders(deadline.plusNanos(1), zone, ZoneOffset.UTC).isExpired(order));
        assertThrows(IllegalArgumentException.class, () -> service.markPaid(order, deadline));
        Order paid = service.markPaid(order, deadline.minusNanos(1));
        assertEquals(deadline.minusNanos(1), paid.paidAt());
        assertFalse(orders(deadline.plusNanos(1), zone, ZoneOffset.UTC).isExpired(paid));
    }

    static void defaultDateControl(String id, String key, Instant time,
                                   String shanghaiExpected, String otherExpected, LocalDate correct) {
        ZoneId jvm = ZoneId.systemDefault();
        LocalDate observed = time.atZone(jvm).toLocalDate();
        String expected = switch (jvm.getId()) {
            case "Asia/Shanghai" -> shanghaiExpected;
            case "UTC", "America/New_York", "Europe/London", "Asia/Kolkata" -> otherExpected;
            default -> null;
        };
        if (expected != null) {
            assertEquals(date(expected), observed);
            assertEquals(jvm.equals(SHANGHAI), observed.equals(correct));
        }
        // Outside the formal matrix, observe without asserting an unplanned environment value.
        BusinessFixtures.control(id, key, observed);
        BusinessFixtures.control(id, key + "MatchesBusiness", observed.equals(correct));
    }
}
