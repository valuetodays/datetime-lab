package io.github.valuetodays.datetime.orderapi;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.Duration;
import io.github.valuetodays.datetime.lab.business.Order;
import io.github.valuetodays.datetime.lab.business.OrderTimeService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class Exp12OrderServiceTest {
    private static final Instant T0 = Instant.parse("2026-12-31T17:30:00.123456Z");
    private static final Instant P0 = Instant.parse("2026-12-31T17:45:00.654321Z");
    private static final Instant E0 = Instant.parse("2026-12-31T18:00:00.123456Z");
    private static final ZoneId BUSINESS_ZONE = ZoneId.of("Asia/Shanghai");
    private static final String ORDER_ID = "EXP12-UNIT-001";

    private Exp12OrderMapper mapper;
    private Exp12OrderService service;

    @BeforeEach
    void setUp() {
        mapper = mock(Exp12OrderMapper.class);
        OrderTimeService timeService = new OrderTimeService(
                Clock.fixed(T0, ZoneOffset.UTC), BUSINESS_ZONE, Duration.ofMinutes(30));
        service = new Exp12OrderService(mapper, timeService);
    }

    @Test
    void createWritesFixedInstantAndLeavesPaymentFieldsNull() {
        when(mapper.insertTs(any())).thenReturn(1);

        OrderMutationResponse result = service.create("ts", ORDER_ID);

        assertEquals(new OrderMutationResponse(ORDER_ID, "CREATED"), result);
        ArgumentCaptor<Exp12OrderRow> captor = ArgumentCaptor.forClass(Exp12OrderRow.class);
        verify(mapper).insertTs(captor.capture());
        Exp12OrderRow row = captor.getValue();
        assertEquals(T0, row.created);
        assertEquals(E0, row.expired);
        assertNull(row.paid);
        assertNull(row.paidAtOriginal);
        assertNull(row.settlement);
        assertEquals("Asia/Shanghai", row.zone);
    }

    @Test
    void eachEquivalentTextFormIsPersistedWithoutNormalization() {
        String[] inputs = {
                "2027-01-01T01:45:00.654321+08:00",
                "2027-01-01T01:45:00.654321000+08:00",
                "2026-12-31T17:45:00.654321Z",
                "2026-12-31T17:45:00.654321+00:00"
        };
        for (String input : inputs) {
            reset(mapper);
            when(mapper.selectTs(ORDER_ID))
                    .thenReturn(new Exp12OrderRow(
                            new Order(ORDER_ID, T0, E0, null, BUSINESS_ZONE), null, null));
            when(mapper.payTs(any())).thenReturn(1);

            assertEquals(new OrderMutationResponse(ORDER_ID, "PAID"),
                    service.pay("ts", ORDER_ID, input));

            ArgumentCaptor<Exp12OrderRow> captor = ArgumentCaptor.forClass(Exp12OrderRow.class);
            verify(mapper).payTs(captor.capture());
            Exp12OrderRow row = captor.getValue();
            assertEquals(input, row.paidAtOriginal);
            assertEquals(P0, row.paid);
            assertEquals(LocalDate.of(2027, 1, 1), row.settlement);
        }
    }

    @Test
    void getReturnsOriginalTextAndSeparatelyReturnsNormalizedInstant() {
        String original = "2027-01-01T01:45:00.654321000+08:00";
        Order paid = new Order(ORDER_ID, T0, E0, P0, BUSINESS_ZONE);
        when(mapper.selectDt(ORDER_ID)).thenReturn(new Exp12OrderRow(
                paid, LocalDate.of(2027, 1, 1), original));

        OrderApiResponse response = service.get("dt", ORDER_ID);

        assertEquals(original, response.paidAt());
        assertEquals(P0, response.paidAtInstant());
        assertEquals(T0, response.createdAt());
        assertEquals(E0, response.expiredAt());
        assertEquals(LocalDate.of(2027, 1, 1), response.settlementDate());
    }

    @Test
    void missingOffsetIsRejectedBeforeAnyMapperCall() {
        assertThrows(IllegalArgumentException.class,
                () -> service.pay("ts", ORDER_ID, "2027-01-01T01:45:00.654321"));
        verifyNoInteractions(mapper);
    }

    @Test
    void subMicrosecondValueIsRejectedBeforeAnyMapperCall() {
        assertThrows(IllegalArgumentException.class,
                () -> service.pay("ts", ORDER_ID, "2027-01-01T01:45:00.654321001+08:00"));
        verifyNoInteractions(mapper);
    }

    @Test
    void unsupportedStorageIsRejectedBeforeMapperCall() {
        assertThrows(IllegalArgumentException.class,
                () -> service.create("other", ORDER_ID));
        verifyNoInteractions(mapper);
    }
}
