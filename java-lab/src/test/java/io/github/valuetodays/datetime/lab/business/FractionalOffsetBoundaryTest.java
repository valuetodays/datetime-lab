package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BoundaryFixtures.*;

import java.time.zone.ZoneRulesProvider;

class FractionalOffsetBoundaryTest {
    private static final Instant SAMPLE = instant("2026-12-31T18:20:00Z");
    private static final LocalDateTime APPOINTMENT = local("2027-01-01T09:00");

    @Test
    void a29_businessDatesAndDayRanges() {
        // Record actual tzdb versions for all EXP-04 business regions, once per JVM.
        System.out.printf(Locale.ROOT, "[EXP-04] ENV jvmZone=%s expectedZone=%s java=%s locale=%s%n",
                ZoneId.systemDefault(), System.getProperty("lab.expectedTimeZone"),
                System.getProperty("java.runtime.version"), Locale.getDefault());
        for (ZoneId zone : List.of(SHANGHAI, NEW_YORK, KOLKATA, KATHMANDU)) {
            var versions = ZoneRulesProvider.getVersions(zone.getId());
            assertFalse(versions.isEmpty());
            System.out.printf(Locale.ROOT, "[EXP-04] ENV tzdb.%s=%s%n", zone, versions.lastKey());
        }
        BusinessCalendar kolkata = calendar(SAMPLE, KOLKATA, ZoneOffset.UTC);
        BusinessCalendar kathmandu = calendar(SAMPLE, KATHMANDU, ZoneOffset.UTC);
        result("A29", "kolkataLocal", local("2026-12-31T23:50"), kolkata.currentLocalDateTime());
        result("A29", "kathmanduLocal", local("2027-01-01T00:05"), kathmandu.currentLocalDateTime());
        result("A29", "kolkataDate", date("2026-12-31"), kolkata.currentDate());
        result("A29", "kathmanduDate", date("2027-01-01"), kathmandu.currentDate());
        result("A29", "kolkataOffset", offset("+05:30"), SAMPLE.atZone(KOLKATA).getOffset());
        result("A29", "kathmanduOffset", offset("+05:45"), SAMPLE.atZone(KATHMANDU).getOffset());
        TimeRange indiaDay = kolkata.currentDay();
        TimeRange nepalDay = kathmandu.currentDay();
        range("A29", "kolkataDay", indiaDay, "2026-12-30T18:30:00Z", "2026-12-31T18:30:00Z", Duration.ofHours(24));
        range("A29", "kathmanduDay", nepalDay, "2026-12-31T18:15:00Z", "2027-01-01T18:15:00Z", Duration.ofHours(24));
        assertTrue(indiaDay.contains(SAMPLE));
        assertTrue(nepalDay.contains(SAMPLE));
        assertNotEquals(kolkata.currentDate(), kathmandu.currentDate());
        for (ZoneId clockZone : List.of(ZoneId.systemDefault(), SHANGHAI)) {
            BusinessCalendar india = calendar(SAMPLE, KOLKATA, clockZone);
            BusinessCalendar nepal = calendar(SAMPLE, KATHMANDU, clockZone);
            assertEquals(kolkata.currentLocalDateTime(), india.currentLocalDateTime());
            assertEquals(kathmandu.currentLocalDateTime(), nepal.currentLocalDateTime());
            assertEquals(kolkata.currentDate(), india.currentDate());
            assertEquals(kathmandu.currentDate(), nepal.currentDate());
            assertEquals(indiaDay, india.currentDay());
            assertEquals(nepalDay, nepal.currentDay());
        }
        LocalDateTime truncated = LocalDateTime.ofInstant(SAMPLE, offset("+05:00"));
        control("A29", "truncatedOffsetLocal", local("2026-12-31T23:20"), truncated);
        control("A29", "truncatedOffsetDate", date("2026-12-31"), truncated.toLocalDate());
        assertNotEquals(kathmandu.currentDate(), truncated.toLocalDate());
        defaultDateControl("A29", "defaultDate", SAMPLE, "2027-01-01", "2026-12-31", kathmandu.currentDate());
    }

    @Test
    void a29_appointmentRoundTripsAndDifference() {
        AppointmentTimeService service = new AppointmentTimeService();
        Instant india = service.toInstant(APPOINTMENT, KOLKATA);
        Instant nepal = service.toInstant(APPOINTMENT, KATHMANDU);
        result("A29", "kolkataAppointment", instant("2027-01-01T03:30:00Z"), india);
        result("A29", "kathmanduAppointment", instant("2027-01-01T03:15:00Z"), nepal);
        result("A29", "kolkataRoundTrip", local("2027-01-01T09:00"), service.toLocal(india, KOLKATA));
        result("A29", "kathmanduRoundTrip", local("2027-01-01T09:00"), service.toLocal(nepal, KATHMANDU));
        result("A29", "appointmentDifference", Duration.ofMinutes(15), Duration.between(nepal, india));
    }
}
