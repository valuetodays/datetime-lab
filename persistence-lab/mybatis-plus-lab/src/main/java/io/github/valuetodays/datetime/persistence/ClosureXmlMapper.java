package io.github.valuetodays.datetime.persistence;
import org.apache.ibatis.annotations.*;
@Mapper public interface ClosureXmlMapper {
    SpecialEntity normal(@Param("id") String id);
    SpecialEntity automatic(@Param("id") String id);
}
