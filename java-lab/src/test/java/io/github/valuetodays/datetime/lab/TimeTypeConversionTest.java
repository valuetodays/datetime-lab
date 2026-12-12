package io.github.valuetodays.datetime.lab;

import org.junit.jupiter.api.Test;

import java.time.*;
import java.util.*;

import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.TimeFixtures.*;

import java.sql.Timestamp;
import java.time.temporal.ChronoUnit;

class TimeTypeConversionTest {
    @Test
    void a04_instantRoundTrips() {
        assertEquals(FIXED.truncatedTo(ChronoUnit.MILLIS), Date.from(FIXED).toInstant());
        assertEquals(FIXED, Timestamp.from(FIXED).toInstant());
        assertEquals(FIXED, FIXED.atOffset(ZoneOffset.ofHours(8)).toInstant());
        assertEquals(FIXED, FIXED.atZone(BUSINESS).toInstant());
        LocalDateTime local = LocalDateTime.ofInstant(FIXED, BUSINESS);
        assertEquals(BUSINESS_LOCAL, local);
        assertEquals(FIXED, local.atZone(BUSINESS).toInstant());
        observe("A04", "Date round-trip (millis)", Date.from(FIXED).toInstant());
        observe("A04", "Timestamp round-trip", Timestamp.from(FIXED).toInstant());
        observe("A04", "explicit local round-trip", local.atZone(BUSINESS).toInstant());
    }

    @Test
    void a04_timestampAndDefaultZoneConversions() {
        Timestamp fromInstant = Timestamp.from(FIXED);
        assertEquals(expectedDefaultLocal(), fromInstant.toLocalDateTime());

        // The selected local sample is outside DST transition windows in
        // the five configured zones. Legacy Timestamp.valueOf uses JVM local time.
        LocalDateTime wall = BUSINESS_LOCAL;
        Instant interpreted = wall.atZone(defaultZone()).toInstant();
        Timestamp fromLocal = Timestamp.valueOf(wall);
        assertEquals(interpreted, fromLocal.toInstant());
        assertEquals(wall, fromLocal.toLocalDateTime());
        assertEquals(FIXED, wall.atZone(BUSINESS).toInstant());
        observe("A04", "Timestamp.from -> local", fromInstant.toLocalDateTime());
        observe("A04", "Timestamp.valueOf -> instant", fromLocal.toInstant());
        observe("A04", "same local, explicit Shanghai", wall.atZone(BUSINESS).toInstant());
    }
}
