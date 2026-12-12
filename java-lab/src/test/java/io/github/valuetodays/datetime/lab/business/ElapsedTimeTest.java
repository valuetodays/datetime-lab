package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BusinessFixtures.*;

import java.util.concurrent.atomic.AtomicLong;

class ElapsedTimeTest {
    @Test
    void a15_eventIntervalAndPrecision() {
        ElapsedTimeService service = ElapsedTimeService.system();
        Duration interval = service.eventInterval(T0, PAYMENT);
        Duration precise = service.eventInterval(T0, NANO);
        assertEquals(Duration.ofSeconds(900), interval);
        assertEquals(Duration.ofNanos(123456789), precise);
        assertThrows(IllegalArgumentException.class, () -> service.eventInterval(PAYMENT, T0));
        result("A15", "eventIntervalSeconds", interval.getSeconds());
        result("A15", "preciseIntervalNanos", precise.toNanos());
    }

    @Test
    void a15_simulatedMonotonicElapsedTime() {
        AtomicLong ticker = new AtomicLong(1000000000L);
        ElapsedTimeService service = new ElapsedTimeService(ticker::get);
        long start = service.start();
        ticker.set(1250000000L);
        Duration elapsed = service.elapsedSince(start);
        assertEquals(Duration.ofNanos(250000000L), elapsed);
        assertEquals(250L, elapsed.toMillis());
        result("A15", "elapsedNanos", elapsed.toNanos());
        result("A15", "elapsedMillis", elapsed.toMillis());
    }

    @Test
    void a15_realMonotonicObservation() {
        ElapsedTimeService service = ElapsedTimeService.system();
        long start = service.start();
        Duration observed = service.elapsedSince(start);
        assertFalse(observed.isNegative());
        // A real runtime sample is deliberately excluded from comparison.
        control("A15", "liveElapsedNanos", observed.toNanos());
    }
}
