package io.github.valuetodays.datetime.lab;

import org.junit.jupiter.api.Test;

import java.time.*;
import java.util.*;

import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.TimeFixtures.*;

import java.util.function.Supplier;

class CurrentTimeTest {
    @Test
    void a02_fixedClockSeparatesInstantAndLocalTime() {
        Clock clock = defaultClock();
        assertEquals(FIXED, Instant.now(clock));
        assertEquals(EPOCH_MILLI, clock.millis());
        assertEquals(expectedDefaultLocal(), LocalDateTime.now(clock));
        assertEquals(expectedDefaultLocal().toLocalDate(), LocalDate.now(clock));
        assertEquals(expectedDefaultLocal().toLocalTime(), LocalTime.now(clock));
        ZonedDateTime zoned = ZonedDateTime.now(clock);
        OffsetDateTime offset = OffsetDateTime.now(clock);
        assertEquals(FIXED, zoned.toInstant());
        assertEquals(FIXED, offset.toInstant());
        assertEquals(expectedDefaultOffset(), offset.getOffset());
        assertEquals(defaultZone(), zoned.getZone());

        observe("A02", "fixed Instant.now(clock)", Instant.now(clock));
        observe("A02", "fixed clock.millis", clock.millis());
        observe("A02", "fixed LocalDateTime.now(clock)", LocalDateTime.now(clock));
        observe("A02", "fixed LocalDate.now(clock)", LocalDate.now(clock));
        observe("A02", "fixed LocalTime.now(clock)", LocalTime.now(clock));
        observe("A02", "fixed ZonedDateTime.now(clock)", zoned);
        observe("A02", "fixed OffsetDateTime.now(clock)", offset);
    }

    @Test
    void a02_realClockObservation() {
        // Real samples are separate from deterministic assertions. Allow small
        // clock-resolution differences, not an hours-long time zone shift.
        long before = System.currentTimeMillis();
        long millis = System.currentTimeMillis();
        Instant instant = Instant.now();
        Date date = new Date();
        ZonedDateTime zoned = ZonedDateTime.now();
        OffsetDateTime offset = OffsetDateTime.now();
        long after = System.currentTimeMillis();
        for (long value : new long[]{millis, instant.toEpochMilli(), date.getTime(),
                zoned.toInstant().toEpochMilli(), offset.toInstant().toEpochMilli()}) {
            assertTrue(value >= before - 1000 && value <= after + 1000,
                    "Clock sample outside observation window: " + value);
        }
        assertEquals(defaultZone(), zoned.getZone());
        assertEquals(defaultZone().getRules().getOffset(offset.toInstant()), offset.getOffset());
        observe("A02", "live System.currentTimeMillis", millis);
        observe("A02", "live Instant.now", instant);
        observe("A02", "live Date.getTime", date.getTime());
        observe("A02", "live Date.toString", date);
        observe("A02", "live ZonedDateTime.now", zoned);
        observe("A02", "live OffsetDateTime.now", offset);
        observe("A02", "live LocalDateTime.now", observeLocal(LocalDateTime::now));
        observe("A02", "live LocalDate.now", observeLocal(LocalDate::now));
        observe("A02", "live LocalTime.now", observeLocal(LocalTime::now));
    }

    // Project the real observation window onto the corresponding local type.
    // Sampling at both endpoints handles ordinary midnight crossings; the
    // min/max check also tolerates a DST overlap during the observation.
    private static <T extends Comparable<? super T>> T observeLocal(Supplier<T> now) {
        T before = now.get();
        T value = now.get();
        T after = now.get();
        if (before.compareTo(after) <= 0) {
            assertTrue(before.compareTo(value) <= 0 && value.compareTo(after) <= 0);
        }
        return value;
    }
}
