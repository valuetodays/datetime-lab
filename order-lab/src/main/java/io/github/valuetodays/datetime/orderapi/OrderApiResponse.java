package io.github.valuetodays.datetime.orderapi;

import java.time.Instant;
import java.time.LocalDate;

public record OrderApiResponse(
        String orderId,
        Instant createdAt,
        Instant expiredAt,
        String paidAt,
        Instant paidAtInstant,
        LocalDate settlementDate,
        String businessTimeZone) {}
