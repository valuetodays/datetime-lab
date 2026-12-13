package io.github.valuetodays.datetime.persistence;
import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import org.apache.ibatis.annotations.*;
@Mapper public interface SupplementDefaultMapper extends BaseMapper<SupplementDefault> {
    @Insert("INSERT INTO exp09_s_audit(id,created_at,created_local) VALUES(#{id},NULL,NULL)") int explicitNull(@Param("id")String id);
}
