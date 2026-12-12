package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BoundaryFixtures.*;

class DateBoundaryTest {
    @Test
    void a23_midnightAndAdjacentDays() {
        Instant boundary = instant("2027-01-01T16:00:00Z");
        BusinessCalendar before = calendar("2027-01-01T15:59:59.999999999Z", SHANGHAI);
        BusinessCalendar after = calendar(boundary, SHANGHAI, ZoneOffset.UTC);
        result("A23", "beforeDate", date("2027-01-01"), before.currentDate());
        result("A23", "atDate", date("2027-01-02"), after.currentDate());
        TimeRange first = before.currentDay();
        TimeRange second = after.currentDay();
        range("A23", "firstDay", first, "2026-12-31T16:00:00Z", "2027-01-01T16:00:00Z", Duration.ofHours(24));
        range("A23", "secondDay", second, "2027-01-01T16:00:00Z", "2027-01-02T16:00:00Z", Duration.ofHours(24));
        adjacent(first, second);
        assertEquals(first, before.day(date("2027-01-01")));
        assertEquals(second, after.day(date("2027-01-02")));
        assertEquals(before.currentDate(), calendar(boundary.minusNanos(1), SHANGHAI, ZoneId.systemDefault()).currentDate());
        BusinessCalendar otherClock = calendar(boundary, SHANGHAI, ZoneId.systemDefault());
        assertEquals(after.currentDate(), otherClock.currentDate());
        assertEquals(second, otherClock.currentDay());
        defaultDateControl("A23", "defaultDate", boundary, "2027-01-02", "2027-01-01", after.currentDate());
    }

    @Test
    void a23_orderDeadlineAndSettlementAcrossMidnight() {
        expiration("A23", SHANGHAI, "2027-01-01T15:45:00Z", "2027-01-01T16:15:00Z",
                "2027-01-01T23:45", "2027-01-02T00:15", "+08:00", "+08:00");
        OrderTimeService service = orders(instant("2027-01-01T15:45:00Z"), SHANGHAI, ZoneId.systemDefault());
        Order paid = service.markPaid(service.create("A23-PAID"), instant("2027-01-01T16:00:00Z"));
        result("A23", "settlementDate", date("2027-01-02"), service.settlementDate(paid).orElseThrow());
    }

    @Test
    void a24_monthBoundaryAndCalendarRanges() {
        BusinessCalendar before = calendar("2027-01-31T15:59:59.999999999Z", SHANGHAI);
        BusinessCalendar after = calendar("2027-01-31T16:00:00Z", SHANGHAI);
        result("A24", "beforeDate", date("2027-01-31"), before.currentDate());
        result("A24", "atDate", date("2027-02-01"), after.currentDate());
        result("A24", "beforeMonth", YearMonth.parse("2027-01"), YearMonth.from(before.currentDate()));
        result("A24", "atMonth", YearMonth.parse("2027-02"), YearMonth.from(after.currentDate()));
        TimeRange jan = before.month(YearMonth.parse("2027-01"));
        TimeRange feb = before.month(YearMonth.parse("2027-02"));
        TimeRange apr = before.month(YearMonth.parse("2027-04"));
        range("A24", "jan", jan, "2026-12-31T16:00:00Z", "2027-01-31T16:00:00Z", Duration.ofDays(31));
        range("A24", "feb", feb, "2027-01-31T16:00:00Z", "2027-02-28T16:00:00Z", Duration.ofDays(28));
        range("A24", "apr", apr, "2027-03-31T16:00:00Z", "2027-04-30T16:00:00Z", Duration.ofDays(30));
        assertEquals(jan, before.currentMonth());
        assertEquals(feb, after.currentMonth());
        adjacent(jan, feb);
        Instant wrong = jan.startInclusive().plus(Duration.ofDays(30));
        control("A24", "fixed30DayEnd", instant("2027-01-30T16:00:00Z"), wrong);
        assertNotEquals(jan.endExclusive(), wrong);
    }

    @Test
    void a24_monthEndArithmeticControls() {
        LocalDate jan31 = date("2027-01-31");
        control("A24", "plusOneMonth", date("2027-02-28"), jan31.plusMonths(1));
        control("A24", "plus30Days", date("2027-03-02"), jan31.plusDays(30));
        control("A24", "twoSequentialMonths", date("2027-03-28"), jan31.plusMonths(1).plusMonths(1));
        control("A24", "plusTwoMonths", date("2027-03-31"), jan31.plusMonths(2));
    }

    @Test
    void a25_yearBoundaryAndCalendarRanges() {
        Instant boundary = instant("2026-12-31T16:00:00Z");
        BusinessCalendar before = calendar("2026-12-31T15:59:59.999999999Z", SHANGHAI);
        BusinessCalendar after = calendar(boundary, SHANGHAI, ZoneOffset.UTC);
        BusinessCalendar baseline = calendar("2026-12-31T17:30:00Z", SHANGHAI);
        result("A25", "beforeDate", date("2026-12-31"), before.currentDate());
        result("A25", "atDate", date("2027-01-01"), after.currentDate());
        result("A25", "baselineDate", date("2027-01-01"), baseline.currentDate());
        result("A25", "beforeYear", Year.of(2026), Year.from(before.currentDate()));
        result("A25", "atYear", Year.of(2027), Year.from(after.currentDate()));
        result("A25", "baselineYear", Year.of(2027), Year.from(baseline.currentDate()));
        TimeRange y2026 = before.year(Year.of(2026));
        TimeRange y2027 = after.year(Year.of(2027));
        range("A25", "year2026", y2026, "2025-12-31T16:00:00Z", "2026-12-31T16:00:00Z", Duration.ofDays(365));
        range("A25", "year2027", y2027, "2026-12-31T16:00:00Z", "2027-12-31T16:00:00Z", Duration.ofDays(365));
        assertEquals(y2026, before.currentYear());
        assertEquals(y2027, after.currentYear());
        assertEquals(y2027, baseline.currentYear());
        adjacent(y2026, y2027);
        TimeRange month = after.currentMonth();
        TimeRange day = after.currentDay();
        verifyRange(month, "2026-12-31T16:00:00Z", "2027-01-31T16:00:00Z", Duration.ofDays(31));
        verifyRange(day, "2026-12-31T16:00:00Z", "2027-01-01T16:00:00Z", Duration.ofHours(24));
        assertEquals(y2027.startInclusive(), month.startInclusive());
        assertEquals(y2027.startInclusive(), day.startInclusive());
        int utcYear = boundary.atOffset(ZoneOffset.UTC).getYear();
        control("A25", "utcYear", 2026, utcYear);
        assertNotEquals(after.currentDate().getYear(), utcYear);
    }
}
