package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BusinessFixtures.*;

class OrderExpirationTest {
    @Test
    void a09_expirationFromCreationPreservesPrecision() {
        Order order = order();
        assertEquals(DEADLINE, order.expiredAt());
        assertEquals(Duration.ofSeconds(1800), Duration.between(order.createdAt(), order.expiredAt()));
        Order precise = orders(NANO, BUSINESS).create(ID);
        assertEquals(Instant.parse("2026-12-31T18:00:00.123456789Z"), precise.expiredAt());
        result("A09", "expiredAt", order.expiredAt());
        result("A09", "validitySeconds", Duration.between(order.createdAt(), order.expiredAt()).getSeconds());
        result("A09", "nanoExpiredAt", precise.expiredAt());
    }

    @Test
    void a09_creationReadsClockOnce() {
        java.util.concurrent.atomic.AtomicInteger reads = new java.util.concurrent.atomic.AtomicInteger();
        Clock changing = new Clock() {
            public ZoneId getZone() { return ZoneOffset.UTC; }
            public Clock withZone(ZoneId zone) { return Clock.fixed(T0, zone); }
            public Instant instant() { return T0.plusSeconds(reads.getAndIncrement()); }
        };
        Order order = new OrderTimeService(changing, BUSINESS, VALIDITY).create(ID);
        assertEquals(1, reads.get());
        assertEquals(T0, order.createdAt());
        assertEquals(DEADLINE, order.expiredAt());
        result("A09", "clockReads", reads.get());
    }

    @Test
    void a10_expirationBoundaryAndPaidOrder() {
        Order order = order();
        boolean before = orders(Instant.parse("2026-12-31T17:59:59.999999999Z"), BUSINESS).isExpired(order);
        boolean exact = orders(DEADLINE, ZoneOffset.UTC).isExpired(order);
        boolean after = orders(Instant.parse("2026-12-31T18:00:00.000000001Z"), BUSINESS).isExpired(order);
        Order paid = orders(T0, ZoneOffset.UTC).markPaid(order, PAYMENT);
        boolean paidAfter = orders(Instant.parse("2026-12-31T18:01:00Z"), BUSINESS).isExpired(paid);
        assertFalse(before);
        assertTrue(exact);
        assertTrue(after);
        assertFalse(paidAfter);
        result("A10", "beforeDeadline", before);
        result("A10", "atDeadline", exact);
        result("A10", "afterDeadline", after);
        result("A10", "paidAfterDeadline", paidAfter);
    }
}
