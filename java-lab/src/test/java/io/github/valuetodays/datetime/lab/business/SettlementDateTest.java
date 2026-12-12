package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BusinessFixtures.*;

class SettlementDateTest {
    @Test
    void a12_unpaidAndBaselinePayment() {
        OrderTimeService service = orders(T0, ZoneOffset.UTC);
        Order order = service.create(ID);
        assertTrue(service.settlementDate(order).isEmpty());
        Order paid = service.markPaid(order, PAYMENT);
        assertEquals(PAYMENT, paid.paidAt());
        assertEquals(Optional.of(LocalDate.parse("2027-01-01")), service.settlementDate(paid));
        result("A12", "unpaidSettlementDate", service.settlementDate(order).orElse(null));
        result("A12", "paidAt", paid.paidAt());
        result("A12", "settlementDate", service.settlementDate(paid).orElseThrow());
    }

    @Test
    void a12_crossBusinessMidnight() {
        // Independent valid orders, both created at Shanghai 23:50.
        OrderTimeService service = orders(Instant.parse("2026-12-31T15:50:00Z"), BUSINESS);
        Order before = service.markPaid(service.create(ID), Instant.parse("2026-12-31T15:59:59.999999999Z"));
        Order exact = service.markPaid(service.create(ID), Instant.parse("2026-12-31T16:00:00Z"));
        assertEquals(Optional.of(LocalDate.parse("2026-12-31")), service.settlementDate(before));
        assertEquals(Optional.of(LocalDate.parse("2027-01-01")), service.settlementDate(exact));
        assertEquals(Instant.parse("2026-12-31T15:50:00Z"), exact.createdAt());
        result("A12", "beforeMidnightSettlement", service.settlementDate(before).orElseThrow());
        result("A12", "atMidnightSettlement", service.settlementDate(exact).orElseThrow());
    }
}
