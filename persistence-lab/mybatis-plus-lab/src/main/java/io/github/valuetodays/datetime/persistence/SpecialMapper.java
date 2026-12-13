package io.github.valuetodays.datetime.persistence;
import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import org.apache.ibatis.annotations.*;
@Mapper public interface SpecialMapper extends BaseMapper<SpecialEntity> {
    int xmlInsert(@Param("et")SpecialEntity entity);
    int xmlUpdate(@Param("et")SpecialEntity entity);
    SpecialEntity xmlRead(@Param("id")String id);
}
