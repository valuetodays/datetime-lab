package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BoundaryFixtures.*;

class LeapYearBoundaryTest {
    @Test
    void a26_februaryLeapDayAndYearRanges() {
        BusinessCalendar cal = calendar("2024-02-29T00:00:00Z", SHANGHAI);
        TimeRange leap = cal.month(YearMonth.parse("2024-02"));
        TimeRange common = cal.month(YearMonth.parse("2023-02"));
        TimeRange day = cal.day(date("2024-02-29"));
        TimeRange year = cal.year(Year.of(2024));
        range("A26", "leapFeb", leap, "2024-01-31T16:00:00Z", "2024-02-29T16:00:00Z", Duration.ofDays(29));
        range("A26", "commonFeb", common, "2023-01-31T16:00:00Z", "2023-02-28T16:00:00Z", Duration.ofDays(28));
        range("A26", "leapDay", day, "2024-02-28T16:00:00Z", "2024-02-29T16:00:00Z", Duration.ofHours(24));
        range("A26", "leapYear", year, "2023-12-31T16:00:00Z", "2024-12-31T16:00:00Z", Duration.ofDays(366));
        TimeRange leapMarch = cal.month(YearMonth.parse("2024-03"));
        TimeRange commonMarch = cal.month(YearMonth.parse("2023-03"));
        TimeRange marchDay = cal.day(date("2024-03-01"));
        verifyRange(leapMarch, "2024-02-29T16:00:00Z", "2024-03-31T16:00:00Z", Duration.ofDays(31));
        verifyRange(commonMarch, "2023-02-28T16:00:00Z", "2023-03-31T16:00:00Z", Duration.ofDays(31));
        verifyRange(marchDay, "2024-02-29T16:00:00Z", "2024-03-01T16:00:00Z", Duration.ofHours(24));
        adjacent(leap, leapMarch);
        adjacent(common, commonMarch);
        adjacent(day, marchDay);
        assertTrue(leap.contains(day.startInclusive()));
        assertTrue(leap.contains(day.endExclusive().minusNanos(1)));
        assertEquals(leap, cal.currentMonth());
        assertEquals(day, cal.currentDay());
        assertEquals(year, cal.currentYear());
        Instant wrong = year.startInclusive().plus(Duration.ofDays(365));
        control("A26", "fixed365DayEnd", instant("2024-12-30T16:00:00Z"), wrong);
        assertNotEquals(year.endExclusive(), wrong);
    }

    @Test
    void a26_nativeLeapRulesAndInvalidDates() {
        control("A26", "leapFeb28PlusDay", date("2024-02-29"), date("2024-02-28").plusDays(1));
        control("A26", "leapFeb29PlusDay", date("2024-03-01"), date("2024-02-29").plusDays(1));
        control("A26", "commonFeb28PlusDay", date("2023-03-01"), date("2023-02-28").plusDays(1));
        control("A26", "leapDayPlusYear", date("2025-02-28"), date("2024-02-29").plusYears(1));
        control("A26", "leap2000", true, Year.of(2000).isLeap());
        control("A26", "leap2024", true, Year.of(2024).isLeap());
        control("A26", "leap2023", false, Year.of(2023).isLeap());
        control("A26", "leap2100", false, Year.of(2100).isLeap());
        DateTimeException common = assertThrows(DateTimeException.class, () -> LocalDate.of(2023, 2, 29));
        DateTimeException century = assertThrows(DateTimeException.class, () -> LocalDate.of(2100, 2, 29));
        control("A26", "invalid2023", "DateTimeException", common.getClass().getSimpleName());
        control("A26", "invalid2100", "DateTimeException", century.getClass().getSimpleName());
    }
}
