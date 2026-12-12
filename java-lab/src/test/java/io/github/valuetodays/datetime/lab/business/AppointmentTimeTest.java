package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BusinessFixtures.*;

class AppointmentTimeTest {
    @Test
    void a16_explicitAppointmentZoneAndRoundTrip() {
        AppointmentTimeService service = new AppointmentTimeService();
        LocalDateTime local = LocalDateTime.parse("2027-01-01T09:00:00");
        Instant shanghai = service.toInstant(local, BUSINESS);
        Instant utc = service.toInstant(local, ZoneOffset.UTC);
        assertEquals(Instant.parse("2027-01-01T01:00:00Z"), shanghai);
        assertEquals(local, service.toLocal(shanghai, BUSINESS));
        assertEquals(Instant.parse("2027-01-01T09:00:00Z"), utc);
        result("A16", "shanghaiAppointment", shanghai);
        result("A16", "shanghaiRoundTrip", service.toLocal(shanghai, BUSINESS));
        result("A16", "explicitUtcAppointment", utc);
    }

    @Test
    void a16_negativeControlDefaultAppointmentZone() {
        ZoneId zone = ZoneId.systemDefault();
        LocalDateTime local = LocalDateTime.parse("2027-01-01T09:00:00");
        Instant wrong = local.atZone(zone).toInstant();
        String expected = BAD_APPOINTMENT.get(zone.getId());
        if (expected != null) {
            assertEquals(Instant.parse(expected), wrong);
        }
        control("A16", "defaultAppointment", wrong);
        control("A16", "matchesCorrect", wrong.equals(new AppointmentTimeService().toInstant(local, BUSINESS)));
    }
}
