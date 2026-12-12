package io.github.valuetodays.datetime.lab.business;

import java.time.*;
import java.util.Objects;

/** Minimal immutable order for the time experiments. */
public record Order(String orderId, Instant createdAt, Instant expiredAt,
                    Instant paidAt, ZoneId businessTimeZone) {
    public Order {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(createdAt);
        Objects.requireNonNull(expiredAt);
        Objects.requireNonNull(businessTimeZone);
        if (!expiredAt.isAfter(createdAt)) {
            throw new IllegalArgumentException("Expiration must be after creation");
        }
        if (paidAt != null && (paidAt.isBefore(createdAt) || !paidAt.isBefore(expiredAt))) {
            throw new IllegalArgumentException("Payment must be within the order validity window");
        }
    }
}
