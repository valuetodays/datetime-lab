package io.github.valuetodays.datetime.order;
import java.time.*;
import io.github.valuetodays.datetime.lab.business.Order;
public final class OrderRow {
    public String id;
    public Instant created, expired, paid;
    public LocalDate settlement;
    public String zone;
    public OrderRow() {}
    public OrderRow(Order o, LocalDate date) {
        id=o.orderId(); created=o.createdAt(); expired=o.expiredAt(); paid=o.paidAt();
        settlement=date; zone=o.businessTimeZone().getId();
    }
    public Order order(){return new Order(id,created,expired,paid,ZoneId.of(zone));}
}
