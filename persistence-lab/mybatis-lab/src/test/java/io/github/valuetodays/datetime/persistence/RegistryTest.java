package io.github.valuetodays.datetime.persistence;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import org.apache.ibatis.type.*;
import org.apache.ibatis.mapping.*;
import org.apache.ibatis.session.Configuration;
import java.time.Instant;
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;

public class RegistryTest {
    static class Marker {}
    static class MarkerHandler extends BaseTypeHandler<Marker>{
        @Override public void setNonNullParameter(PreparedStatement s,int i,Marker v,JdbcType t)throws SQLException{s.setLong(i,11);}
        @Override public Marker getNullableResult(ResultSet r,String c){return new Marker();}
        @Override public Marker getNullableResult(ResultSet r,int c){return new Marker();}
        @Override public Marker getNullableResult(CallableStatement r,int c){return new Marker();}
    }
    static class OtherMarkerHandler extends MarkerHandler{
        @Override public void setNonNullParameter(PreparedStatement s,int i,Marker v,JdbcType t)throws SQLException{s.setLong(i,22);}
    }
    @MappedTypes(Instant.class) @MappedJdbcTypes(value=JdbcType.BIGINT,includeNullJdbcType=true)
    public static class AnnotatedEpoch extends Handlers.Epoch {
        @Override long units(){return 1000;}
    }
    private static PreparedStatement recorder(List<String> log){
        return (PreparedStatement)Proxy.newProxyInstance(PreparedStatement.class.getClassLoader(),new Class<?>[]{PreparedStatement.class},(p,m,a)->{
            if(m.getName().startsWith("set")){log.add(m.getName()+":"+a[1]);return null;}
            if(m.getName().equals("toString"))return "recorder";
            throw new UnsupportedOperationException(m.getName());
        });
    }
    @Test void exactThenNull() throws Exception {
        var r=new TypeHandlerRegistry();
        r.register(Instant.class,JdbcType.BIGINT,new Handlers.EpochMillis());
        assertInstanceOf(Handlers.EpochMillis.class,r.getTypeHandler(Instant.class,JdbcType.BIGINT));
        assertInstanceOf(InstantTypeHandler.class,r.getTypeHandler(Instant.class,JdbcType.TIMESTAMP));
        List<String> log=new ArrayList<>();
        r.getTypeHandler(Instant.class,JdbcType.BIGINT).setParameter(recorder(log),1,Instant.ofEpochSecond(10),JdbcType.BIGINT);
        assertEquals(List.of("setLong:10000"),log);
    }
    @Test void existingMappingIsNotRebuilt(){
        var c=new Configuration();
        var old=new ParameterMapping.Builder(c,"value",Instant.class).build();
        c.getTypeHandlerRegistry().register(Instant.class,new Handlers.EpochMillis());
        var now=new ParameterMapping.Builder(c,"value",Instant.class).build();
        assertInstanceOf(InstantTypeHandler.class,old.getTypeHandler());
        assertInstanceOf(Handlers.EpochMillis.class,now.getTypeHandler());
        assertInstanceOf(InstantTypeHandler.class,new Configuration().getTypeHandlerRegistry().getTypeHandler(Instant.class));
    }
    @Test void soleAndMultiple()throws Exception{
        var r=new TypeHandlerRegistry();
        r.register(Marker.class,JdbcType.BIGINT,new MarkerHandler());
        assertInstanceOf(MarkerHandler.class,r.getTypeHandler(Marker.class,JdbcType.DATE));
        r.register(Marker.class,JdbcType.INTEGER,new OtherMarkerHandler());
        assertNull(r.getTypeHandler(Marker.class,JdbcType.DATE));
        r.register(Marker.class,JdbcType.BIGINT,new OtherMarkerHandler());
        var log=new ArrayList<String>();
        r.getTypeHandler(Marker.class,JdbcType.BIGINT).setParameter(recorder(log),1,new Marker(),JdbcType.BIGINT);
        assertEquals(List.of("setLong:22"),log);
    }
    @Test void annotationAndExplicitOverride(){
        var c=new Configuration();
        c.getTypeHandlerRegistry().register(AnnotatedEpoch.class);
        assertInstanceOf(AnnotatedEpoch.class,c.getTypeHandlerRegistry().getTypeHandler(Instant.class));
        assertInstanceOf(AnnotatedEpoch.class,c.getTypeHandlerRegistry().getTypeHandler(Instant.class,JdbcType.BIGINT));
        var mapping=new ParameterMapping.Builder(c,"v",new Handlers.TimestampInstant()).javaType(Instant.class).build();
        assertInstanceOf(Handlers.TimestampInstant.class,mapping.getTypeHandler());
        var result=new ResultMapping.Builder(c,"v","v",new Handlers.UtcDatetime()).javaType(Instant.class).build();
        assertInstanceOf(Handlers.UtcDatetime.class,result.getTypeHandler());
    }
    @Test void nullAndJdbcType()throws Exception{
        var log=new ArrayList<String>();var ps=recorder(log);
        var h=new InstantTypeHandler();
        h.setParameter(ps,1,null,JdbcType.OTHER);h.setParameter(ps,2,null,JdbcType.TIMESTAMP);
        assertEquals(List.of("setNull:1111","setNull:93"),log);
        assertEquals(JdbcType.OTHER,new Configuration().getJdbcTypeForNull());
    }
    @Test void unknownDispatchesRuntimeType()throws Exception{
        var c=new Configuration();var h=c.getTypeHandlerRegistry().getUnknownTypeHandler();
        var log=new ArrayList<String>();h.setParameter(recorder(log),1,42L,null);
        assertEquals(List.of("setLong:42"),log);
    }
    @Test void dateSpecificJdbcTypeChangesApi()throws Exception{
        var r=new TypeHandlerRegistry();var log=new ArrayList<String>();var ps=recorder(log);
        var d=new java.util.Date(0);
        r.getTypeHandler(java.util.Date.class,JdbcType.DATE).setParameter(ps,1,d,JdbcType.DATE);
        r.getTypeHandler(java.util.Date.class,JdbcType.TIME).setParameter(ps,2,d,JdbcType.TIME);
        r.getTypeHandler(java.util.Date.class).setParameter(ps,3,d,JdbcType.TIMESTAMP);
        assertTrue(log.get(0).startsWith("setDate:"));assertTrue(log.get(1).startsWith("setTime:"));assertTrue(log.get(2).startsWith("setTimestamp:"));
    }
}
