package io.github.valuetodays.datetime.orderquery;

import com.baomidou.mybatisplus.core.MybatisConfiguration;
import io.github.valuetodays.datetime.persistence.Handlers;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.type.*;
import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;

/** Explicit -Dtest=QueryContractChecks; not part of EXP-10's six default test methods. */
class QueryContractChecks {
    @Test void strictBoundaries(){
        Instant x=Instant.parse("2027-01-01T12:00:00.123456Z");
        assertDoesNotThrow(()->QueryBounds.validate(x,x));
        assertEquals("RANGE_REVERSED",assertThrows(IllegalArgumentException.class,()->QueryBounds.validate(x.plusNanos(1000),x)).getMessage());
        assertEquals("RANGE_REQUIRED",assertThrows(IllegalArgumentException.class,()->QueryBounds.validate(x,null)).getMessage());
        assertEquals("PRECISION_UNSUPPORTED",assertThrows(IllegalArgumentException.class,()->QueryBounds.validate(x.plusNanos(1),x.plusNanos(1000))).getMessage());
        assertEquals("PRECISION_UNSUPPORTED",assertThrows(IllegalArgumentException.class,()->QueryBounds.validate(x,x.plusNanos(1))).getMessage());
    }
    @Test void calendarBoundaries(){
        var sh=QueryBounds.period("day","2027-01-01",ZoneId.of("Asia/Shanghai"));
        assertEquals(Instant.parse("2026-12-31T16:00:00Z"),sh.startInclusive());
        assertEquals(Instant.parse("2027-01-01T16:00:00Z"),sh.endExclusive());
        assertEquals(23,QueryBounds.period("day","2026-03-08",ZoneId.of("America/New_York")).duration().toHours());
        assertEquals(25,QueryBounds.period("day","2026-11-01",ZoneId.of("America/New_York")).duration().toHours());
        assertEquals(23,QueryBounds.period("day","2026-03-29",ZoneId.of("Europe/London")).duration().toHours());
        assertEquals(25,QueryBounds.period("day","2026-10-25",ZoneId.of("Europe/London")).duration().toHours());
        assertEquals(LocalDate.of(2028,3,1),QueryBounds.dates("month","2028-02").end());
    }
    @Test void ceilNotImplicit(){
        assertEquals(0,QueryBounds.ceilMicros(Instant.ofEpochSecond(-1,999999999)));
        assertEquals(-1,QueryBounds.ceilMicros(Instant.ofEpochSecond(-1,999998999)));
        assertEquals(Instant.parse("2027-01-01T12:00:00.123457Z"),
                QueryBounds.fromMicros(QueryBounds.ceilMicros(Instant.parse("2027-01-01T12:00:00.123456001Z"))));
        assertThrows(ArithmeticException.class,()->QueryBounds.ceilMicros(QueryBounds.fromMicros(Long.MAX_VALUE).plusNanos(1)));
    }
    @Test void explicitMappings()throws Exception{
        var c=new MybatisConfiguration();
        String resource="exp11/OrderQueryMapper.xml";
        try(var in=getClass().getClassLoader().getResourceAsStream(resource)){
            assertNotNull(in);
            new XMLMapperBuilder(in,c,resource,c.getSqlFragments()).parse();
        }
        Instant t=Instant.parse("2027-01-01T00:00:00Z");
        var handlers=Map.of("ts",Handlers.TimestampInstant.class,"dt",Handlers.UtcDatetime.class,"us",Handlers.EpochMicros.class);
        int n=0;
        for(String s:List.of("ts","dt","us"))for(String f:List.of("created","paid","expired","settlement"))for(String op:List.of("ids","count")){
            boolean date=f.equals("settlement");
            var p=date?QueryRequest.dates("test-%",null,LocalDate.of(2027,1,1),LocalDate.of(2027,1,2)):
                    QueryRequest.events("test-%",null,t,t.plusSeconds(1));
            var ms=c.getMappedStatement(OrderQueryMain.statement(op,s,f));
            var bound=ms.getBoundSql(p);
            assertTrue(bound.getSql().contains("exp11_order_"+s));
            assertTrue(bound.getSql().contains(">= ?"));assertTrue(bound.getSql().contains("< ?"));
            assertEquals(3,bound.getParameterMappings().size());
            for(int idx:List.of(1,2)){
                var pm=bound.getParameterMappings().get(idx);
                assertEquals(idx==1?"start":"end",pm.getProperty());
                assertEquals(date?LocalDate.class:Instant.class,pm.getJavaType());
                assertEquals(date?JdbcType.DATE:s.equals("us")?JdbcType.BIGINT:JdbcType.TIMESTAMP,pm.getJdbcType());
                assertEquals(date?LocalDateTypeHandler.class:handlers.get(s),pm.getTypeHandler().getClass());
            }
            var filtered=date?QueryRequest.dates("test-%","Asia/Shanghai",LocalDate.of(2027,1,1),LocalDate.of(2027,1,2)):
                    QueryRequest.events("test-%","Asia/Shanghai",t,t.plusSeconds(1));
            assertEquals(4,ms.getBoundSql(filtered).getParameterMappings().size());
            n++;
        }
        assertEquals(24,n);
    }
    @Test void finalReportCalendar()throws Exception{
        assertEquals(29,QueryReport.labels("month","2028-02").size());
        assertEquals("2028-02-29",QueryReport.labels("month","2028-02").getLast());
        assertEquals(12,QueryReport.labels("year","2027").size());
        assertEquals("2027-12",QueryReport.labels("year","2027").getLast());
        assertEquals(QueryReport.digest(List.of("b","a")),QueryReport.digest(List.of("a","b")));
        assertNotEquals(QueryReport.digest(List.of("a","a")),QueryReport.digest(List.of("a")));
    }
    @Test void scopeAndDates(){
        var d=LocalDate.of(2027,1,1);
        assertThrows(IllegalArgumentException.class,()->QueryRequest.dates("bad%scope-%",null,d,d));
        assertThrows(IllegalArgumentException.class,()->QueryRequest.dates("scope-%",null,d.plusDays(1),d));
        assertDoesNotThrow(()->QueryRequest.dates("scope-%",null,d,d));
    }
}
