package io.github.valuetodays.datetime.orderapi;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface Exp12OrderMapper {
    int insertTs(Exp12OrderRow row);
    int payTs(Exp12OrderRow row);
    Exp12OrderRow selectTs(@Param("id") String id);

    int insertDt(Exp12OrderRow row);
    int payDt(Exp12OrderRow row);
    Exp12OrderRow selectDt(@Param("id") String id);

    int insertUs(Exp12OrderRow row);
    int payUs(Exp12OrderRow row);
    Exp12OrderRow selectUs(@Param("id") String id);
}
