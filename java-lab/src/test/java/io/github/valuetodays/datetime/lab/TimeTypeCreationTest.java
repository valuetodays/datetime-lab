package io.github.valuetodays.datetime.lab;

import org.junit.jupiter.api.Test;

import java.time.*;
import java.util.*;

import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.TimeFixtures.*;

import java.sql.Timestamp;

class TimeTypeCreationTest {
    @Test
    void a03_timePointsAndLocalValues() {
        Date date = Date.from(FIXED);
        Timestamp timestamp = Timestamp.from(FIXED);
        LocalDateTime local = BUSINESS_LOCAL;
        OffsetDateTime offset = FIXED.atOffset(ZoneOffset.ofHours(8));
        ZonedDateTime zoned = FIXED.atZone(BUSINESS);

        assertEquals(EPOCH_MILLI, date.getTime());
        assertEquals(FIXED, timestamp.toInstant());
        assertEquals(123456789, timestamp.getNanos());
        assertEquals(local, offset.toLocalDateTime());
        assertEquals(local, zoned.toLocalDateTime());
        assertEquals(FIXED, offset.toInstant());
        assertEquals(FIXED, zoned.toInstant());
        assertEquals(BUSINESS, zoned.getZone());
        assertEquals(ZoneOffset.ofHours(8), offset.getOffset());
        assertEquals(LocalDate.of(2027, 1, 1), local.toLocalDate());
        assertEquals(LocalTime.of(1, 30, 0, 123456789), local.toLocalTime());

        observe("A03", "Instant", FIXED);
        observe("A03", "Date display (JVM zone)", date);
        observe("A03", "Timestamp display (JVM zone)", timestamp);
        observe("A03", "LocalDateTime (no zone)", local);
        observe("A03", "LocalDate", local.toLocalDate());
        observe("A03", "LocalTime", local.toLocalTime());
        observe("A03", "OffsetDateTime", offset);
        observe("A03", "ZonedDateTime", zoned);
        observe("A03", "ZoneId", BUSINESS);
        observe("A03", "ZoneOffset", offset.getOffset());
    }

    @Test
    void a03_calendarClockDurationAndPeriod() {
        Calendar implicit = Calendar.getInstance();
        Calendar explicit = Calendar.getInstance(TimeZone.getTimeZone(BUSINESS), Locale.ROOT);
        implicit.setTimeInMillis(EPOCH_MILLI);
        explicit.setTimeInMillis(EPOCH_MILLI);
        assertEquals(defaultZone(), implicit.getTimeZone().toZoneId());
        assertEquals(BUSINESS, explicit.getTimeZone().toZoneId());
        assertEquals(expectedDefaultLocal().getHour(), implicit.get(Calendar.HOUR_OF_DAY));
        assertEquals(1, explicit.get(Calendar.HOUR_OF_DAY));
        assertEquals(EPOCH_MILLI, implicit.getTimeInMillis());
        assertEquals(EPOCH_MILLI, explicit.getTimeInMillis());

        Duration duration = Duration.ofMinutes(30);
        Period period = Period.ofDays(1);
        Clock clock = Clock.fixed(FIXED, BUSINESS);
        assertEquals(1800L, duration.getSeconds());
        assertEquals(1, period.getDays());
        assertEquals(FIXED, clock.instant());
        assertEquals(BUSINESS, clock.getZone());
        observe("A03", "Calendar default zone/hour", implicit.getTimeZone().getID() + "/" + implicit.get(Calendar.HOUR_OF_DAY));
        observe("A03", "Calendar explicit zone/hour", explicit.getTimeZone().getID() + "/" + explicit.get(Calendar.HOUR_OF_DAY));
        observe("A03", "Duration", duration);
        observe("A03", "Period", period);
        observe("A03", "Clock", clock);
    }
}
