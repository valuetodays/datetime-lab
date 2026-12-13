package io.github.valuetodays.datetime.lab.business;

import java.time.*;
import java.util.Objects;
import java.util.Optional;

/** Time-related order rules only; no payment infrastructure. */
public final class OrderTimeService {
    private final Clock clock;
    private final ZoneId businessZone;
    private final Duration validity;

    public OrderTimeService(Clock clock, ZoneId businessZone, Duration validity) {
        this.clock = Objects.requireNonNull(clock);
        this.businessZone = Objects.requireNonNull(businessZone);
        this.validity = Objects.requireNonNull(validity);
        if (validity.isZero() || validity.isNegative()) {
            throw new IllegalArgumentException("Validity must be positive");
        }
    }

    public Order create(String orderId) {
        Instant created = clock.instant(); // Read once.
        return new Order(orderId, created, created.plus(validity), null, businessZone);
    }

    public Order markPaid(Order order, Instant paidAt) {
        Objects.requireNonNull(paidAt);
        if (order.paidAt() != null) {
            throw new IllegalStateException("Order already paid");
        }
        return new Order(order.orderId(), order.createdAt(), order.expiredAt(),
                paidAt, order.businessTimeZone());
    }

    /** True when an unpaid order has reached its deadline. */
    public boolean isExpired(Order order) {
        return isExpired(order, clock.instant());
    }

    public boolean isExpired(Order order, Instant now) {
        Objects.requireNonNull(now);
        return order.paidAt() == null && !now.isBefore(order.expiredAt());
    }

    public Optional<LocalDate> settlementDate(Order order) {
        return Optional.ofNullable(order.paidAt())
                .map(paid -> paid.atZone(order.businessTimeZone()).toLocalDate());
    }
}
