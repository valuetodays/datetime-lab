package io.github.valuetodays.datetime.lab;

import org.junit.jupiter.api.Test;

import java.time.*;
import java.util.*;

import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.TimeFixtures.*;

import java.sql.Timestamp;
import java.text.SimpleDateFormat;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

class TimeFormattingTest {
    @Test
    void a05_defaultAndExplicitFormatting() {
        Date date = Date.from(FIXED);
        Timestamp timestamp = Timestamp.from(FIXED);
        SimpleDateFormat legacy = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSSXXX", Locale.ROOT);
        String defaultLegacy = legacy.format(date);
        String expectedLegacy = DateTimeFormatter.ofPattern("uuuu-MM-dd'T'HH:mm:ss.SSSXXX", Locale.ROOT)
                .format(expectedDefaultLocal().atOffset(expectedDefaultOffset()));
        assertEquals(expectedLegacy, defaultLegacy);

        legacy.setTimeZone(TimeZone.getTimeZone("UTC"));
        assertEquals("2026-12-31T17:30:00.123Z", legacy.format(date));
        DateTimeFormatter explicit = DateTimeFormatter.ISO_INSTANT;
        assertEquals("2026-12-31T17:30:00.123456789Z", explicit.format(FIXED));
        DateTimeFormatter localFormatter = DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm:ss", Locale.ROOT);
        assertEquals(localFormatter.format(expectedDefaultLocal()),
                localFormatter.withZone(defaultZone()).format(FIXED));

        observe("A05", "Date.toString", date.toString());
        observe("A05", "Timestamp.toString", timestamp.toString());
        observe("A05", "Instant.toString", FIXED.toString());
        observe("A05", "SimpleDateFormat default", defaultLegacy);
        observe("A05", "SimpleDateFormat UTC", legacy.format(date));
        observe("A05", "DateTimeFormatter JVM zone", localFormatter.withZone(defaultZone()).format(FIXED));
        observe("A05", "DateTimeFormatter ISO_INSTANT", explicit.format(FIXED));
    }

    @Test
    void a05_parsingRequiresTimeSemantics() throws Exception {
        String withOffset = "2027-01-01T01:30:00.123456789+08:00";
        assertEquals(FIXED, OffsetDateTime.parse(withOffset).toInstant());
        assertEquals(FIXED, Instant.parse("2026-12-31T17:30:00.123456789Z"));
        String withoutOffset = "2027-01-01T01:30:00.123456789";
        LocalDateTime local = LocalDateTime.parse(withoutOffset);
        assertThrows(DateTimeParseException.class, () -> Instant.parse(withoutOffset));
        assertEquals(FIXED, local.atZone(BUSINESS).toInstant());

        SimpleDateFormat legacy = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS", Locale.ROOT);
        legacy.setLenient(false);
        String input = "2027-01-01 01:30:00.123";
        Instant implicit = legacy.parse(input).toInstant();
        assertEquals(local.withNano(123000000).atZone(defaultZone()).toInstant(), implicit);
        legacy.setTimeZone(TimeZone.getTimeZone(BUSINESS));
        assertEquals(Instant.ofEpochMilli(EPOCH_MILLI), legacy.parse(input).toInstant());
        observe("A05", "offset parsed instant", OffsetDateTime.parse(withOffset).toInstant());
        observe("A05", "offset-less local", local);
        observe("A05", "legacy default parsed instant", implicit);
        observe("A05", "legacy Shanghai parsed instant", legacy.parse(input).toInstant());
    }
}
