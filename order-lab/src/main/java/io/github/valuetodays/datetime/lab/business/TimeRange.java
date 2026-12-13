package io.github.valuetodays.datetime.lab.business;

import java.time.*;
import java.util.Objects;

/** Half-open time interval [startInclusive, endExclusive). */
public record TimeRange(Instant startInclusive, Instant endExclusive) {
    public TimeRange {
        Objects.requireNonNull(startInclusive);
        Objects.requireNonNull(endExclusive);
        if (endExclusive.isBefore(startInclusive)) {
            throw new IllegalArgumentException("End must not precede start");
        }
    }

    public boolean contains(Instant value) {
        return !value.isBefore(startInclusive) && value.isBefore(endExclusive);
    }

    public Duration duration() {
        return Duration.between(startInclusive, endExclusive);
    }
}
