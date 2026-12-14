package io.github.valuetodays.datetime.orderapi;

import java.time.Instant;
import java.time.LocalDate;

public record OrderApiResponse(
        String orderId,
        Instant createdAt,
        Instant expiredAt,
        Instant paidAt,
        LocalDate settlementDate,
        String businessTimeZone) {}
