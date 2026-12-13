package io.github.valuetodays.datetime.persistence;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import org.apache.ibatis.type.*;
import java.time.Instant;
import java.util.Date;

class ContractTest {
    @Test void registryDefault(){var r=new TypeHandlerRegistry();assertInstanceOf(InstantTypeHandler.class,r.getTypeHandler(Instant.class));}
    @Test void jdbcTypeIsSelectionNotBinding(){var r=new TypeHandlerRegistry();assertInstanceOf(InstantTypeHandler.class,r.getTypeHandler(Instant.class,JdbcType.DATE));}
    @Test void legacySpecial(){var r=new TypeHandlerRegistry();assertInstanceOf(DateOnlyTypeHandler.class,r.getTypeHandler(Date.class,JdbcType.DATE));assertInstanceOf(TimeOnlyTypeHandler.class,r.getTypeHandler(Date.class,JdbcType.TIME));}
    @Test void negative(){assertEquals(-1,Handlers.encode(Instant.ofEpochSecond(-1,999999999),1000));assertEquals(-1123457,Handlers.encode(Instant.ofEpochSecond(-2,876543211),1000000));}
    @Test void range(){for(long x:new long[]{Long.MIN_VALUE,Long.MAX_VALUE,0,-1})for(long u:new long[]{1000,1000000})assertEquals(x,Handlers.encode(Handlers.decode(x,u),u));}
    @Test void overflow(){assertThrows(ArithmeticException.class,()->Handlers.encode(Instant.MAX,1000000));}
}
