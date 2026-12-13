package io.github.valuetodays.datetime.persistence;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import org.apache.ibatis.annotations.*;

@Mapper public interface AuditMapper extends BaseMapper<AuditEntity> {
    int customInsert(@Param("et") AuditEntity entity);
    int customUpdate(@Param("et") AuditEntity entity);
    int withoutEntity(@Param("id")String id,@Param("payload")String payload);
}
