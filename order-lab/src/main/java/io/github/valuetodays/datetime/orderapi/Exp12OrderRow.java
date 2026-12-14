package io.github.valuetodays.datetime.orderapi;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import io.github.valuetodays.datetime.lab.business.Order;

/** EXP-12 persistence row; isolated from the accepted EXP-10/11 row model. */
public final class Exp12OrderRow {
    public String id;
    public Instant created;
    public Instant expired;
    public Instant paid;
    public String paidAtOriginal;
    public LocalDate settlement;
    public String zone;

    public Exp12OrderRow() {}

    public Exp12OrderRow(Order order, LocalDate settlement, String paidAtOriginal) {
        this.id = order.orderId();
        this.created = order.createdAt();
        this.expired = order.expiredAt();
        this.paid = order.paidAt();
        this.paidAtOriginal = paidAtOriginal;
        this.settlement = settlement;
        this.zone = order.businessTimeZone().getId();
    }

    public Order order() {
        return new Order(id, created, expired, paid, ZoneId.of(zone));
    }
}
