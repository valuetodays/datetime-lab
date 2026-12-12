package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BusinessFixtures.*;

class ReportTimeRangeTest {
    private static void assertRange(TimeRange range, String start, String end) {
        assertEquals(Instant.parse(start), range.startInclusive());
        assertEquals(Instant.parse(end), range.endExclusive());
        assertFalse(range.contains(Instant.parse(start).minusNanos(1)));
        assertTrue(range.contains(Instant.parse(start)));
        assertTrue(range.contains(Instant.parse(end).minusNanos(1)));
        assertFalse(range.contains(Instant.parse(end)));
    }

    @Test
    void a13_dailyRangeAndMembership() {
        BusinessCalendar cal = calendar(ZoneOffset.UTC);
        TimeRange range = cal.currentDay();
        assertRange(range, "2026-12-31T16:00:00Z", "2027-01-01T16:00:00Z");
        List<Boolean> actual = List.of(
                range.contains(Instant.parse("2026-12-31T15:59:59.999999999Z")),
                range.contains(Instant.parse("2026-12-31T16:00:00Z")),
                range.contains(T0),
                range.contains(Instant.parse("2027-01-01T15:59:59.999999999Z")),
                range.contains(Instant.parse("2027-01-01T16:00:00Z")));
        assertEquals(List.of(false, true, true, true, false), actual);
        long hits = actual.stream().filter(Boolean::booleanValue).count();
        assertEquals(3L, hits);
        assertEquals(Duration.ofHours(24), range.duration());
        assertEquals(range.startInclusive(), cal.day(LocalDate.parse("2026-12-31")).endExclusive());
        assertEquals(range.endExclusive(), cal.day(LocalDate.parse("2027-01-02")).startInclusive());
        assertEquals(range, calendar(BUSINESS).currentDay());
        result("A13", "start", range.startInclusive());
        result("A13", "endExclusive", range.endExclusive());
        result("A13", "membership", actual);
        result("A13", "hits", hits);
        result("A13", "duration", range.duration());
    }

    @Test
    void a14_monthlyAndYearlyRanges() {
        BusinessCalendar cal = calendar(ZoneOffset.UTC);
        TimeRange month = cal.currentMonth();
        TimeRange year = cal.currentYear();
        assertRange(month, "2026-12-31T16:00:00Z", "2027-01-31T16:00:00Z");
        assertRange(year, "2026-12-31T16:00:00Z", "2027-12-31T16:00:00Z");
        assertEquals(month.startInclusive(), cal.month(YearMonth.of(2026, 12)).endExclusive());
        assertEquals(month.endExclusive(), cal.month(YearMonth.of(2027, 2)).startInclusive());
        assertEquals(year.startInclusive(), cal.year(Year.of(2026)).endExclusive());
        assertEquals(year.endExclusive(), cal.year(Year.of(2028)).startInclusive());
        assertEquals(month, calendar(BUSINESS).currentMonth());
        assertEquals(year, calendar(BUSINESS).currentYear());
        result("A14", "monthStart", month.startInclusive());
        result("A14", "monthEndExclusive", month.endExclusive());
        result("A14", "yearStart", year.startInclusive());
        result("A14", "yearEndExclusive", year.endExclusive());
    }
}
