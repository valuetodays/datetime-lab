package io.github.valuetodays.datetime.orderquery;

import io.github.valuetodays.datetime.order.OrderRow;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface QuerySeedMapper {
    int insertTs(OrderRow row);
    int payTs(OrderRow row);
    List<OrderRow> allTs();
    int insertDt(OrderRow row);
    int payDt(OrderRow row);
    List<OrderRow> allDt();
    int insertUs(OrderRow row);
    int payUs(OrderRow row);
    List<OrderRow> allUs();
}
