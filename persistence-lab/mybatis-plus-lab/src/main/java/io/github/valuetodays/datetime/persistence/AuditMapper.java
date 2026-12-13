package io.github.valuetodays.datetime.persistence;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import org.apache.ibatis.annotations.*;

@Mapper public interface AuditMapper extends BaseMapper<AuditEntity> {
    @Insert("INSERT INTO exp09_app_audit(id,payload,created_at,updated_at,created_local,updated_local) VALUES(#{et.id},#{et.payload},#{et.createdAt},#{et.updatedAt},#{et.createdLocal},#{et.updatedLocal})")
    int customInsert(@Param("et") AuditEntity entity);
    @Update("UPDATE exp09_app_audit SET payload=#{et.payload}, updated_at=#{et.updatedAt}, updated_local=#{et.updatedLocal} WHERE id=#{et.id}")
    int customUpdate(@Param("et") AuditEntity entity);
    @Update("UPDATE exp09_app_audit SET payload=#{payload} WHERE id=#{id}")
    int withoutEntity(@Param("id")String id,@Param("payload")String payload);
}
