package io.github.valuetodays.datetime.springlab;

import org.springframework.stereotype.Service;
import java.time.*;

@Service
public class BusinessTimeService {
    private final Clock clock;
    private final ZoneId businessZone = ZoneId.of("Asia/Shanghai");

    public BusinessTimeService(Clock clock) {
        this.clock = clock;
    }

    public record OrderTime(String orderId, Instant createdAt, Instant expiredAt,
                            LocalDate businessDate, String businessZone,
                            Instant reportStart, Instant reportEndExclusive) {}

    public record AppointmentTime(LocalDateTime scheduledLocal, String businessZone,
                                  Instant scheduledInstant) {}

    public OrderTime order() {
        Instant created = clock.instant();
        LocalDate date = created.atZone(businessZone).toLocalDate();
        return new OrderTime("ORDER-001", created, created.plus(Duration.ofMinutes(30)),
                date, businessZone.getId(), date.atStartOfDay(businessZone).toInstant(),
                date.plusDays(1).atStartOfDay(businessZone).toInstant());
    }

    public Instant event(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("eventAt is required");
        }
        // OffsetDateTime requires an explicit offset, including Z.
        return OffsetDateTime.parse(input).toInstant();
    }

    public AppointmentTime appointment(String local, String zone) {
        if (local == null || zone == null || zone.isBlank()) {
            throw new IllegalArgumentException("Local time and business zone are required");
        }
        LocalDateTime value = LocalDateTime.parse(local);
        ZoneId business = ZoneId.of(zone);
        if (!ZoneId.getAvailableZoneIds().contains(zone)) {
            throw new IllegalArgumentException("An IANA region zone is required");
        }
        var offsets = business.getRules().getValidOffsets(value);
        if (offsets.size() != 1) {
            throw new IllegalArgumentException("Appointment has no unique offset");
        }
        return new AppointmentTime(value, business.getId(), value.toInstant(offsets.get(0)));
    }
}
