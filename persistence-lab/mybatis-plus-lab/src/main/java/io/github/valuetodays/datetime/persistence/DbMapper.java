package io.github.valuetodays.datetime.persistence;
import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import org.apache.ibatis.annotations.*;

@Mapper public interface DbMapper extends BaseMapper<DbEntity> {
    @Insert("INSERT INTO exp09_db_audit(id,payload,created_at,updated_at,created_local,updated_local) VALUES(#{id},'a',NULL,NULL,NULL,NULL)")
    int explicitNull(@Param("id")String id);
    @Insert("INSERT INTO exp09_db_required(id,payload,created_at,updated_at,created_local,updated_local) VALUES(#{id},'a',NULL,NULL,NULL,NULL)")
    int requiredNull(@Param("id")String id);
    @Insert("INSERT INTO exp09_db_audit(id,payload,created_at,updated_at,created_local,updated_local) VALUES(#{id},'a',NOW(6),CURRENT_TIMESTAMP(6),NOW(6),CURRENT_TIMESTAMP(6))")
    int nowValue(@Param("id")String id);
    @Insert("INSERT INTO exp09_db_audit(id,payload,created_at,updated_at,created_local,updated_local) VALUES(#{id},'a',UTC_TIMESTAMP(6),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6))")
    int utcValue(@Param("id")String id);
    @Update("UPDATE exp09_db_audit SET payload=#{payload} WHERE id=#{id}")
    int payload(@Param("id")String id,@Param("payload")String payload);
    @Update("UPDATE exp09_db_audit SET payload='b', updated_at=created_at,updated_local=created_local WHERE id=#{id}")
    int preserveUpdate(@Param("id")String id);
    @Update("UPDATE exp09_db_audit SET updated_at=CURRENT_TIMESTAMP(6),updated_local=CURRENT_TIMESTAMP(6) WHERE id=#{id}")
    int forceUpdate(@Param("id")String id);
}
