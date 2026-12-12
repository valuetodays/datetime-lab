package io.github.valuetodays.datetime.lab.business;

import java.time.*;
import java.util.Objects;
import java.util.function.LongSupplier;

/** Event time difference and monotonic elapsed time are distinct concepts. */
public final class ElapsedTimeService {
    private final LongSupplier nanoTime;

    public ElapsedTimeService(LongSupplier nanoTime) {
        this.nanoTime = Objects.requireNonNull(nanoTime);
    }

    public static ElapsedTimeService system() {
        return new ElapsedTimeService(System::nanoTime);
    }

    public Duration eventInterval(Instant start, Instant end) {
        if (end.isBefore(start)) {
            throw new IllegalArgumentException("End must not precede start");
        }
        return Duration.between(start, end);
    }

    public long start() {
        return nanoTime.getAsLong();
    }

    public Duration elapsedSince(long startReading) {
        // Subtraction is the intended nanoTime usage, including counter wrap.
        long elapsed = nanoTime.getAsLong() - startReading;
        if (elapsed < 0) {
            throw new IllegalArgumentException("Invalid elapsed time");
        }
        return Duration.ofNanos(elapsed);
    }
}
