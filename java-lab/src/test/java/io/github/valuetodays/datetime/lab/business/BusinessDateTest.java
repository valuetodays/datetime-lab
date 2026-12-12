package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BusinessFixtures.*;

class BusinessDateTest {
    @Test
    void a11_businessDateUsesBusinessZoneNotClockZone() {
        for (ZoneId clockZone : List.of(ZoneOffset.UTC, BUSINESS, ZoneId.systemDefault())) {
            BusinessCalendar cal = calendar(clockZone);
            assertEquals(LocalDateTime.parse("2027-01-01T01:30:00"), cal.currentLocalDateTime());
            LocalDate date = cal.currentDate();
            assertEquals(LocalDate.parse("2027-01-01"), date);
            assertEquals(2027, date.getYear());
            assertEquals(1, date.getMonthValue());
            assertEquals(DayOfWeek.FRIDAY, date.getDayOfWeek());
        }
        BusinessCalendar cal = calendar(ZoneOffset.UTC);
        LocalDate date = cal.currentDate();
        result("A11", "localDateTime", cal.currentLocalDateTime());
        result("A11", "date", date);
        result("A11", "year", date.getYear());
        result("A11", "month", date.getMonthValue());
        result("A11", "weekday", date.getDayOfWeek());
    }

    @Test
    void a11_negativeControlDefaultBusinessDate() {
        ZoneId zone = ZoneId.systemDefault();
        LocalDate wrong = LocalDate.now(clock(T0, zone));
        if (BAD_CREATION.containsKey(zone.getId())) {
            assertEquals(LocalDate.parse(zone.equals(BUSINESS) ? "2027-01-01" : "2026-12-31"), wrong);
        }
        control("A11", "defaultDate", wrong);
        control("A11", "matchesCorrect", wrong.equals(calendar(ZoneOffset.UTC).currentDate()));
    }
}
