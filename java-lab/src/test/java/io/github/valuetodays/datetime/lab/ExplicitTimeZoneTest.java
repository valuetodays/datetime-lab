package io.github.valuetodays.datetime.lab;

import org.junit.jupiter.api.Test;

import java.time.*;
import java.util.*;

import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.TimeFixtures.*;

class ExplicitTimeZoneTest {
    @Test
    void a07_businessDateIndependentOfDefaultZone() {
        LocalDate implicit = LocalDate.now(defaultClock());
        LocalDate explicit = LocalDate.now(Clock.fixed(FIXED, BUSINESS));
        assertEquals(expectedDefaultLocal().toLocalDate(), implicit);
        assertEquals(LocalDate.of(2027, 1, 1), explicit);

        // Negative control: default-zone implementation returns the previous
        // year in UTC, New York, London and Kolkata for this input.
        if (WINTER_LOCAL.containsKey(defaultZone().getId())) {
            assertEquals(defaultZone().equals(BUSINESS), implicit.equals(explicit));
        }
        observe("A07", "implicit business date (bad)", implicit);
        observe("A07", "explicit business date (good)", explicit);
        observe("A07", "dates equal", implicit.equals(explicit));
    }

    @Test
    void a07_sameWallTimeDifferentInstant() {
        Instant implicit = BUSINESS_LOCAL.atZone(defaultZone()).toInstant();
        Instant explicit = BUSINESS_LOCAL.atZone(BUSINESS).toInstant();
        assertEquals(FIXED, explicit);

        // Independent expected epoch differences for the specified matrix.
        Map<String, Long> expectedDifferenceSeconds = Map.of(
                "UTC", 28800L, "Asia/Shanghai", 0L,
                "America/New_York", 46800L, "Europe/London", 28800L,
                "Asia/Kolkata", 9000L);
        Long expected = expectedDifferenceSeconds.get(defaultZone().getId());
        if (expected != null) {
            assertEquals(expected.longValue(), Duration.between(explicit, implicit).getSeconds());
            assertEquals(expected == 0L, implicit.equals(explicit));
        }
        observe("A07", "input local date-time", BUSINESS_LOCAL);
        observe("A07", "implicit instant (bad)", implicit);
        observe("A07", "explicit instant (good)", explicit);
        observe("A07", "difference seconds", Duration.between(explicit, implicit).getSeconds());
    }
}
