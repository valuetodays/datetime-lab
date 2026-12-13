package io.github.valuetodays.datetime.order;
import org.apache.ibatis.annotations.Mapper;
@Mapper
public interface OrderMapper {
    int insertTs(OrderRow row);
    int payTs(OrderRow row);
    OrderRow selectTs(String id);
    int insertDt(OrderRow row);
    int payDt(OrderRow row);
    OrderRow selectDt(String id);
    int insertUs(OrderRow row);
    int payUs(OrderRow row);
    OrderRow selectUs(String id);
}
