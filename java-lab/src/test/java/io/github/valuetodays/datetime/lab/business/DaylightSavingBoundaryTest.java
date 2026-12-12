package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BoundaryFixtures.*;

class DaylightSavingBoundaryTest {
    private final AppointmentTimeService appointments = new AppointmentTimeService();

    @Test
    void a27_gapNaturalDayAndTransition() {
        BusinessCalendar cal = calendar("2026-03-08T07:00:00Z", NEW_YORK);
        TimeRange day = cal.currentDay();
        range("A27", "day", day, "2026-03-08T05:00:00Z", "2026-03-09T04:00:00Z", Duration.ofHours(23));
        TimeRange prev = cal.day(date("2026-03-07"));
        TimeRange next = cal.day(date("2026-03-09"));
        verifyRange(prev, "2026-03-07T05:00:00Z", "2026-03-08T05:00:00Z", Duration.ofHours(24));
        verifyRange(next, "2026-03-09T04:00:00Z", "2026-03-10T04:00:00Z", Duration.ofHours(24));
        adjacent(prev, day);
        adjacent(day, next);
        Instant before = instant("2026-03-08T06:59:59.999999999Z");
        Instant after = instant("2026-03-08T07:00:00Z");
        assertTrue(day.contains(before));
        assertTrue(day.contains(after));
        result("A27", "beforeLocal", local("2026-03-08T01:59:59.999999999"), appointments.toLocal(before, NEW_YORK));
        result("A27", "afterLocal", local("2026-03-08T03:00"), appointments.toLocal(after, NEW_YORK));
        result("A27", "beforeOffset", offset("-05:00"), before.atZone(NEW_YORK).getOffset());
        result("A27", "afterOffset", offset("-04:00"), after.atZone(NEW_YORK).getOffset());
        assertEquals(day, calendar(after, NEW_YORK, ZoneId.systemDefault()).currentDay());
        Instant wrong = day.startInclusive().plus(Duration.ofHours(24));
        control("A27", "fixed24HourEnd", instant("2026-03-09T05:00:00Z"), wrong);
        assertEquals(Duration.ofHours(1), Duration.between(day.endExclusive(), wrong));
    }

    @Test
    void a27_gapAppointmentAndNativePolicies() {
        LocalDateTime missing = local("2026-03-08T02:30");
        control("A27", "validOffsets", List.of(), NEW_YORK.getRules().getValidOffsets(missing));
        IllegalArgumentException rejected = assertThrows(IllegalArgumentException.class,
                () -> appointments.toInstant(missing, NEW_YORK));
        result("A27", "gapRejected", "IllegalArgumentException", rejected.getClass().getSimpleName());
        result("A27", "beforeAppointment", instant("2026-03-08T06:30:00Z"),
                appointments.toInstant(local("2026-03-08T01:30"), NEW_YORK));
        result("A27", "afterAppointment", instant("2026-03-08T07:30:00Z"),
                appointments.toInstant(local("2026-03-08T03:30"), NEW_YORK));
        ZonedDateTime adjusted = missing.atZone(NEW_YORK);
        control("A27", "autoAdjustedLocal", local("2026-03-08T03:30"), adjusted.toLocalDateTime());
        control("A27", "autoAdjustedOffset", offset("-04:00"), adjusted.getOffset());
        control("A27", "autoAdjustedInstant", instant("2026-03-08T07:30:00Z"), adjusted.toInstant());
        DateTimeException oldOffset = assertThrows(DateTimeException.class,
                () -> ZonedDateTime.ofStrict(missing, offset("-05:00"), NEW_YORK));
        DateTimeException newOffset = assertThrows(DateTimeException.class,
                () -> ZonedDateTime.ofStrict(missing, offset("-04:00"), NEW_YORK));
        control("A27", "strictOldOffsetRejected", "DateTimeException", oldOffset.getClass().getSimpleName());
        control("A27", "strictNewOffsetRejected", "DateTimeException", newOffset.getClass().getSimpleName());
        calendarArithmetic("A27", "2026-03-07T12:00-05:00[America/New_York]",
                "2026-03-08T12:00-04:00[America/New_York]", "2026-03-08T16:00:00Z", 23,
                "2026-03-08T13:00-04:00[America/New_York]", "2026-03-08T17:00:00Z");
    }

    @Test
    void a27_fixedOrderValidityAcrossGap() {
        expiration("A27", NEW_YORK, "2026-03-08T06:45:00Z", "2026-03-08T07:15:00Z",
                "2026-03-08T01:45", "2026-03-08T03:15", "-05:00", "-04:00");
        Order order = orders(instant("2026-03-08T06:45:00Z"), NEW_YORK, ZoneOffset.UTC).create("GAP");
        Duration wrong = Duration.between(appointments.toLocal(order.createdAt(), NEW_YORK),
                appointments.toLocal(order.expiredAt(), NEW_YORK));
        control("A27", "localElapsed", Duration.ofMinutes(90), wrong);
        assertNotEquals(Duration.between(order.createdAt(), order.expiredAt()), wrong);
    }

    @Test
    void a28_overlapNaturalDayAndDistinctEvents() {
        BusinessCalendar cal = calendar("2026-11-01T06:30:00Z", NEW_YORK);
        TimeRange day = cal.currentDay();
        range("A28", "day", day, "2026-11-01T04:00:00Z", "2026-11-02T05:00:00Z", Duration.ofHours(25));
        TimeRange prev = cal.day(date("2026-10-31"));
        TimeRange next = cal.day(date("2026-11-02"));
        verifyRange(prev, "2026-10-31T04:00:00Z", "2026-11-01T04:00:00Z", Duration.ofHours(24));
        verifyRange(next, "2026-11-02T05:00:00Z", "2026-11-03T05:00:00Z", Duration.ofHours(24));
        adjacent(prev, day);
        adjacent(day, next);
        Instant first = instant("2026-11-01T05:30:00Z");
        Instant second = instant("2026-11-01T06:30:00Z");
        LocalDateTime firstLocal = appointments.toLocal(first, NEW_YORK);
        LocalDateTime secondLocal = appointments.toLocal(second, NEW_YORK);
        result("A28", "firstLocal", local("2026-11-01T01:30"), firstLocal);
        result("A28", "secondLocal", local("2026-11-01T01:30"), secondLocal);
        result("A28", "firstOffset", offset("-04:00"), first.atZone(NEW_YORK).getOffset());
        result("A28", "secondOffset", offset("-05:00"), second.atZone(NEW_YORK).getOffset());
        result("A28", "eventInterval", Duration.ofHours(1), Duration.between(first, second));
        result("A28", "firstIncluded", true, day.contains(first));
        result("A28", "secondIncluded", true, day.contains(second));
        assertEquals(firstLocal, secondLocal);
        assertNotEquals(first, second);
        assertEquals(day, calendar(second, NEW_YORK, ZoneId.systemDefault()).currentDay());
        Instant wrong = day.startInclusive().plus(Duration.ofHours(24));
        control("A28", "fixed24HourEnd", instant("2026-11-02T04:00:00Z"), wrong);
        assertEquals(Duration.ofHours(1), Duration.between(wrong, day.endExclusive()));
    }

    @Test
    void a28_ambiguousAppointmentAndExplicitOffsets() {
        LocalDateTime repeated = local("2026-11-01T01:30");
        List<ZoneOffset> offsets = NEW_YORK.getRules().getValidOffsets(repeated);
        assertEquals(2, offsets.size());
        assertEquals(Set.of(offset("-04:00"), offset("-05:00")), Set.copyOf(offsets));
        // Sorted text preserves deterministic output without using API list order as an expectation.
        control("A28", "validOffsets", List.of("-04:00", "-05:00"),
                offsets.stream().map(ZoneOffset::getId).sorted().toList());
        IllegalArgumentException rejected = assertThrows(IllegalArgumentException.class,
                () -> appointments.toInstant(repeated, NEW_YORK));
        result("A28", "overlapRejected", "IllegalArgumentException", rejected.getClass().getSimpleName());
        ZonedDateTime automatic = repeated.atZone(NEW_YORK);
        control("A28", "automaticOffset", offset("-04:00"), automatic.getOffset());
        control("A28", "automaticInstant", instant("2026-11-01T05:30:00Z"), automatic.toInstant());
        ZonedDateTime early = ZonedDateTime.ofStrict(repeated, offset("-04:00"), NEW_YORK);
        ZonedDateTime late = ZonedDateTime.ofStrict(repeated, offset("-05:00"), NEW_YORK);
        control("A28", "strictEarlyInstant", instant("2026-11-01T05:30:00Z"), early.toInstant());
        control("A28", "strictLateInstant", instant("2026-11-01T06:30:00Z"), late.toInstant());
        assertEquals(repeated, early.toLocalDateTime());
        assertEquals(repeated, late.toLocalDateTime());
        DateTimeException invalid = assertThrows(DateTimeException.class,
                () -> ZonedDateTime.ofStrict(repeated, offset("-06:00"), NEW_YORK));
        control("A28", "invalidOffsetRejected", "DateTimeException", invalid.getClass().getSimpleName());
        calendarArithmetic("A28", "2026-10-31T12:00-04:00[America/New_York]",
                "2026-11-01T12:00-05:00[America/New_York]", "2026-11-01T17:00:00Z", 25,
                "2026-11-01T11:00-05:00[America/New_York]", "2026-11-01T16:00:00Z");
    }

    @Test
    void a28_fixedOrderValidityAcrossOverlap() {
        expiration("A28", NEW_YORK, "2026-11-01T05:45:00Z", "2026-11-01T06:15:00Z",
                "2026-11-01T01:45", "2026-11-01T01:15", "-04:00", "-05:00");
        Order order = orders(instant("2026-11-01T05:45:00Z"), NEW_YORK, ZoneOffset.UTC).create("OVERLAP");
        Duration wrong = Duration.between(appointments.toLocal(order.createdAt(), NEW_YORK),
                appointments.toLocal(order.expiredAt(), NEW_YORK));
        control("A28", "localElapsed", Duration.ofMinutes(-30), wrong);
        assertNotEquals(Duration.between(order.createdAt(), order.expiredAt()), wrong);
    }

    private static void calendarArithmetic(String id, String start, String periodZoned, String periodInstant,
                                           long periodHours, String durationZoned, String durationInstant) {
        ZonedDateTime origin = ZonedDateTime.parse(start);
        ZonedDateTime byPeriod = origin.plus(Period.ofDays(1));
        ZonedDateTime byDuration = origin.plus(Duration.ofHours(24));
        control(id, "plusPeriodLocal", ZonedDateTime.parse(periodZoned), byPeriod);
        control(id, "plusPeriodInstant", instant(periodInstant), byPeriod.toInstant());
        control(id, "periodElapsed", Duration.ofHours(periodHours), Duration.between(origin.toInstant(), byPeriod.toInstant()));
        control(id, "plusDurationLocal", ZonedDateTime.parse(durationZoned), byDuration);
        control(id, "plusDurationInstant", instant(durationInstant), byDuration.toInstant());
        control(id, "durationElapsed", Duration.ofHours(24), Duration.between(origin.toInstant(), byDuration.toInstant()));
        assertNotEquals(byPeriod.toInstant(), byDuration.toInstant());
    }
}
