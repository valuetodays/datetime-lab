package io.github.valuetodays.datetime.lab.business;

import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.business.BusinessFixtures.*;

class OrderCreationTest {
    @Test
    void a08_createWithExplicitTimeSource() {
        for (ZoneId clockZone : List.of(ZoneOffset.UTC, BUSINESS, ZoneId.systemDefault())) {
            Order order = orders(T0, clockZone).create(ID);
            assertEquals(ID, order.orderId());
            assertEquals(T0, order.createdAt());
            assertNull(order.paidAt());
            assertEquals(BUSINESS, order.businessTimeZone());
            assertEquals(NANO, orders(NANO, clockZone).create(ID).createdAt());
        }
        Order order = order();
        result("A08", "orderId", order.orderId());
        result("A08", "createdAt", order.createdAt());
        result("A08", "paidAt", order.paidAt());
        result("A08", "businessZone", order.businessTimeZone());
        result("A08", "nanoCreatedAt", orders(NANO, BUSINESS).create(ID).createdAt());
    }

    @Test
    void a08_negativeControlTreatsDefaultLocalTimeAsUtc() {
        ZoneId zone = ZoneId.systemDefault();
        Instant wrong = LocalDateTime.now(clock(T0, zone)).toInstant(ZoneOffset.UTC);
        String expected = BAD_CREATION.get(zone.getId());
        if (expected != null) {
            assertEquals(Instant.parse(expected), wrong);
        }
        control("A08", "defaultLocalAsUtc", wrong);
        control("A08", "matchesCorrect", wrong.equals(order().createdAt()));
    }
}
