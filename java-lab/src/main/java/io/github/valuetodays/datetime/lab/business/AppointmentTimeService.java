package io.github.valuetodays.datetime.lab.business;

import java.time.*;
import java.util.Objects;
import java.util.List;

/** Resolve only uniquely defined local appointments for this experiment. */
public final class AppointmentTimeService {
    public Instant toInstant(LocalDateTime local, ZoneId zone) {
        Objects.requireNonNull(local);
        Objects.requireNonNull(zone);
        List<ZoneOffset> offsets = zone.getRules().getValidOffsets(local);
        if (offsets.size() != 1) {
            throw new IllegalArgumentException("Local appointment is nonexistent or ambiguous");
        }
        return local.toInstant(offsets.get(0));
    }

    public LocalDateTime toLocal(Instant instant, ZoneId zone) {
        return LocalDateTime.ofInstant(instant, zone);
    }
}
