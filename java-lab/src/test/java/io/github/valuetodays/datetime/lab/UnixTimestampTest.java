package io.github.valuetodays.datetime.lab;

import org.junit.jupiter.api.Test;

import java.time.*;
import java.util.*;

import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.TimeFixtures.*;

import java.sql.Timestamp;

class UnixTimestampTest {
    @Test
    void a06_unitsAndPrecision() {
        Date date = Date.from(FIXED);
        Timestamp timestamp = Timestamp.from(FIXED);
        assertEquals(EPOCH_SECOND, FIXED.getEpochSecond());
        assertEquals(123456789, FIXED.getNano());
        assertEquals(EPOCH_MILLI, FIXED.toEpochMilli());
        assertEquals(EPOCH_MILLI, date.getTime());
        assertEquals(EPOCH_MILLI, timestamp.getTime());
        assertEquals(123456789, timestamp.getNanos());
        assertEquals(Instant.parse("2026-12-31T17:30:00.123Z"), date.toInstant());
        assertEquals(FIXED, timestamp.toInstant());
        assertEquals(FIXED, Instant.ofEpochSecond(EPOCH_SECOND, 123456789));
        assertEquals(Instant.ofEpochMilli(EPOCH_MILLI), Instant.ofEpochMilli(timestamp.getTime()));
        assertNotEquals(FIXED, Instant.ofEpochMilli(timestamp.getTime()));
        observe("A06", "epoch seconds", FIXED.getEpochSecond());
        observe("A06", "nanosecond fraction", FIXED.getNano());
        observe("A06", "epoch milliseconds", FIXED.toEpochMilli());
        observe("A06", "Date round-trip", date.toInstant());
        observe("A06", "Timestamp.getTime", timestamp.getTime());
        observe("A06", "Timestamp.getNanos", timestamp.getNanos());
        observe("A06", "Timestamp round-trip", timestamp.toInstant());
    }

    @Test
    void a06_beforeUnixEpoch() {
        Instant negative = Instant.parse("1969-12-31T23:59:59.999999999Z");
        assertEquals(-1L, negative.getEpochSecond());
        assertEquals(999999999, negative.getNano());
        assertEquals(-1L, negative.toEpochMilli());
        assertEquals(-1L, Date.from(negative).getTime());
        assertEquals(Instant.ofEpochMilli(-1), Date.from(negative).toInstant());
        Timestamp timestamp = Timestamp.from(negative);
        assertEquals(-1L, timestamp.getTime());
        assertEquals(negative, timestamp.toInstant());
        observe("A06", "negative Instant", negative);
        observe("A06", "negative epoch milliseconds", negative.toEpochMilli());
        observe("A06", "negative Date round-trip", Date.from(negative).toInstant());
        observe("A06", "negative Timestamp round-trip", timestamp.toInstant());
    }
}
