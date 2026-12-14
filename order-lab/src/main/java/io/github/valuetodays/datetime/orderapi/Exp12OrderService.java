package io.github.valuetodays.datetime.orderapi;

import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.Objects;
import java.util.Set;
import io.github.valuetodays.datetime.lab.business.Order;
import io.github.valuetodays.datetime.lab.business.OrderTimeService;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class Exp12OrderService {
    private static final Set<String> STORAGE = Set.of("ts", "dt", "us");
    private static final String ID_PATTERN = "[A-Za-z0-9_-]{1,128}";

    private final Exp12OrderMapper mapper;
    private final OrderTimeService timeService;

    public Exp12OrderService(Exp12OrderMapper mapper, OrderTimeService timeService) {
        this.mapper = Objects.requireNonNull(mapper);
        this.timeService = Objects.requireNonNull(timeService);
    }

    @Transactional
    public OrderMutationResponse create(String storage, String orderId) {
        requireStorage(storage);
        requireOrderId(orderId);
        Order order = timeService.create(orderId);
        requireMicrosecond(order.createdAt());
        requireMicrosecond(order.expiredAt());
        Exp12Evidence.emit("DOMAIN", "CREATE", order.orderId(), order.createdAt().toString(),
                order.expiredAt().toString(), "<NULL>", order.businessTimeZone().getId());

        Exp12OrderRow row = new Exp12OrderRow(order, null);
        int count = switch (storage) {
            case "ts" -> mapper.insertTs(row);
            case "dt" -> mapper.insertDt(row);
            case "us" -> mapper.insertUs(row);
            default -> throw new IllegalArgumentException("unsupported storage");
        };
        if (count != 1) throw new IllegalStateException("EXP12_INSERT_COUNT:" + count);
        Exp12Evidence.emit("DML", "INSERT", storage, orderId, Integer.toString(count));
        return new OrderMutationResponse(orderId, "CREATED");
    }

    @Transactional
    public OrderMutationResponse pay(String storage, String orderId, OffsetDateTime parsed) {
        requireStorage(storage);
        requireOrderId(orderId);
        if (parsed == null) throw new IllegalArgumentException("paidAt is required");
        Instant payment = parsed.toInstant();
        requireMicrosecond(payment);
        Exp12Evidence.emit("DTO", OffsetDateTime.class.getName(), parsed.toString(),
                parsed.getOffset().toString(), payment.toString());

        Exp12OrderRow stored = select(storage, orderId);
        if (stored == null) throw new OrderNotFoundException(orderId);

        Order unpaid = stored.order();
        Order paid = timeService.markPaid(unpaid, payment);
        LocalDate settlementDate = timeService.settlementDate(paid)
                .orElseThrow(() -> new IllegalStateException("missing settlement date"));
        Exp12OrderRow update = new Exp12OrderRow(paid, settlementDate);
        Exp12Evidence.emit("DOMAIN", "PAY", paid.orderId(), paid.createdAt().toString(),
                paid.expiredAt().toString(), paid.paidAt().toString(),
                settlementDate.toString(), paid.businessTimeZone().getId());

        int count = switch (storage) {
            case "ts" -> mapper.payTs(update);
            case "dt" -> mapper.payDt(update);
            case "us" -> mapper.payUs(update);
            default -> throw new IllegalArgumentException("unsupported storage");
        };
        if (count != 1) throw new IllegalStateException("EXP12_UPDATE_COUNT:" + count);
        Exp12Evidence.emit("DML", "UPDATE", storage, orderId, Integer.toString(count));
        return new OrderMutationResponse(orderId, "PAID");
    }

    @Transactional(readOnly = true)
    public OrderApiResponse get(String storage, String orderId) {
        requireStorage(storage);
        requireOrderId(orderId);
        Exp12OrderRow row = select(storage, orderId);
        if (row == null) throw new OrderNotFoundException(orderId);

        Order order = row.order();
        LocalDate expectedSettlement = timeService.settlementDate(order).orElse(null);
        if (!Objects.equals(expectedSettlement, row.settlement)) {
            throw new IllegalStateException("EXP12_SETTLEMENT_MISMATCH");
        }
        Exp12Evidence.emit("DOMAIN", "GET", order.orderId(), order.createdAt().toString(),
                order.expiredAt().toString(),
                order.paidAt() == null ? "<NULL>" : order.paidAt().toString(),
                row.settlement == null ? "<NULL>" : row.settlement.toString(),
                order.businessTimeZone().getId());
        return new OrderApiResponse(order.orderId(), order.createdAt(), order.expiredAt(),
                order.paidAt(), row.settlement, order.businessTimeZone().getId());
    }

    private Exp12OrderRow select(String storage, String orderId) {
        return switch (storage) {
            case "ts" -> mapper.selectTs(orderId);
            case "dt" -> mapper.selectDt(orderId);
            case "us" -> mapper.selectUs(orderId);
            default -> throw new IllegalArgumentException("unsupported storage");
        };
    }

    private static void requireStorage(String storage) {
        if (!STORAGE.contains(storage)) throw new IllegalArgumentException("storage must be ts, dt or us");
    }

    private static void requireOrderId(String orderId) {
        if (orderId == null || !orderId.matches(ID_PATTERN)) {
            throw new IllegalArgumentException("orderId must match " + ID_PATTERN);
        }
    }

    private static void requireMicrosecond(Instant value) {
        if (value.getNano() % 1_000 != 0) {
            throw new IllegalArgumentException("PRECISION_UNSUPPORTED: only exact microseconds are accepted");
        }
    }
}
