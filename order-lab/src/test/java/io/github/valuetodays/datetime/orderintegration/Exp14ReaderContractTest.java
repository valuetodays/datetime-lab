package io.github.valuetodays.datetime.orderintegration;

import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.mapping.BoundSql;
import org.junit.jupiter.api.Test;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;

class Exp14ReaderContractTest {
    private static final String OLD="io.github.valuetodays.datetime.orderquery.OrderQueryMapper.";
    private static final String RESOURCE="exp11/OrderQueryMapper.xml";
    private static final String SCOPE="EXP14-test-J0G0-ts-";
    private static final Instant T=Instant.parse("2026-12-31T17:30:00.123456Z");

    @Test void mapperAdaptationPreservesAll24HistoricalStatements() throws Exception {
        var c=Exp14ReaderMain.configuration(null);
        try(var in=getClass().getClassLoader().getResourceAsStream(RESOURCE)){
            assertNotNull(in);
            new XMLMapperBuilder(in,c,RESOURCE,c.getSqlFragments()).parse();
        }
        int n=0;
        for(String s:List.of("ts","dt","us")) for(String f:List.of("created","paid","expired","settlement")) for(String op:List.of("ids","count")) {
            var scope="EXP14-test-J0G0-"+s+"-";
            var req=Exp14ReaderMain.range(scope,s,f,f.equals("settlement")?"2027-01-01":T.toString(),f.equals("settlement")?"2027-01-02":T.plusNanos(1000).toString());
            String id=Exp14ReaderMain.statement(op,s,f);
            BoundSql before=c.getMappedStatement(OLD+id.substring(Exp14ReaderMain.NS.length())).getBoundSql(req);
            BoundSql after=c.getMappedStatement(id).getBoundSql(req);
            assertEquals(before.getSql().replace("exp11_order_","exp12_order_"),after.getSql());
            assertEquals(before.getParameterMappings().size(),after.getParameterMappings().size());
            for(int j=0;j<before.getParameterMappings().size();j++){
                var a=before.getParameterMappings().get(j);var b=after.getParameterMappings().get(j);
                assertEquals(a.getProperty(),b.getProperty());
                assertEquals(a.getJavaType(),b.getJavaType());
                assertEquals(a.getJdbcType(),b.getJdbcType());
                assertEquals(a.getTypeHandler().getClass(),b.getTypeHandler().getClass());
            }
            n++;
        }
        assertEquals(24,n);
    }

    @Test void cohortReadsAllRowsAndReusesOriginalResultMaps() throws Exception {
        var c=Exp14ReaderMain.configuration(null);
        for(String s:List.of("ts","dt","us")){
            var suffix=Exp14ReaderMain.suffix(s);
            var ms=c.getMappedStatement(Exp14ReaderMain.NS+"rows"+suffix);
            var sql=ms.getBoundSql(Map.of("pattern","EXP14-test-"+s+"-%")).getSql();
            assertTrue(sql.contains("exp12_order_"+s));
            assertTrue(sql.contains("order_id LIKE ?"));
            assertFalse(sql.contains("business_time_zone="));
            assertEquals("io.github.valuetodays.datetime.orderapi.Exp12OrderMapper.map"+suffix,ms.getResultMaps().getFirst().getId());
        }
    }

    @Test void actualWrongBetweenStatementsDifferOnlyByInclusiveBoundary() throws Exception {
        var c=Exp14ReaderMain.configuration(null);
        for(String s:List.of("ts","dt","us"))for(String op:List.of("ids","count")){
            var req=Exp14ReaderMain.range("EXP14-test-"+s+"-",s,"paid",T.toString(),T.plusSeconds(1).toString());
            var correct=c.getMappedStatement(Exp14ReaderMain.statement(op,s,"paid")).getBoundSql(req);
            var wrong=c.getMappedStatement(Exp14ReaderMain.statement(op,s,"between")).getBoundSql(req);
            assertTrue(wrong.getSql().contains("paid_at BETWEEN ? AND ?"));
            assertEquals(correct.getParameterMappings().stream().map(x->x.getTypeHandler().getClass()).toList(),
                         wrong.getParameterMappings().stream().map(x->x.getTypeHandler().getClass()).toList());
        }
    }

    @Test void periodAndStrictRangeContracts() {
        var sh=Exp14ReaderMain.period(SCOPE,"ts","paid","day","2027-01-01",Exp14ReaderMain.BUSINESS_ZONE);
        assertEquals(Instant.parse("2026-12-31T16:00:00Z"),sh.start);
        assertEquals(Instant.parse("2027-01-01T16:00:00Z"),sh.end);
        var utc=Exp14ReaderMain.period(SCOPE,"ts","paid","day","2027-01-01",ZoneOffset.UTC);
        assertEquals(Instant.parse("2027-01-01T00:00:00Z"),utc.start);
        var date=Exp14ReaderMain.period(SCOPE,"ts","settlement","year","2027",Exp14ReaderMain.BUSINESS_ZONE);
        assertEquals(LocalDate.of(2027,1,1),date.start);
        assertEquals(LocalDate.of(2028,1,1),date.end);
        assertDoesNotThrow(()->Exp14ReaderMain.range(SCOPE,"ts","paid",T.toString(),T.toString()));
        assertThrows(IllegalArgumentException.class,()->Exp14ReaderMain.range(SCOPE,"ts","paid",T.plusNanos(1).toString(),T.plusNanos(1000).toString()));
        assertThrows(IllegalArgumentException.class,()->Exp14ReaderMain.range(SCOPE,"ts","paid",T.plusSeconds(1).toString(),T.toString()));
    }

    @Test void wireAndScopeRejectMalformedOrCrossStorageActions() {
        var a=Exp14ReaderMain.Input.parse("case1\trange\tts\t"+SCOPE+"\tpaid\t"+T+"\t"+T);
        assertEquals(List.of("paid",T.toString(),T.toString()),a.args());
        assertEquals(SCOPE+"%",Exp14ReaderMain.pattern(SCOPE,"ts"));
        assertThrows(IllegalArgumentException.class,()->Exp14ReaderMain.pattern("EXP14-test-%-ts-","ts"));
        assertThrows(IllegalArgumentException.class,()->Exp14ReaderMain.pattern(SCOPE,"dt"));
        assertThrows(IllegalArgumentException.class,()->Exp14ReaderMain.Input.parse("case1\trange\tts\t"+SCOPE+"\tpaid"));
        assertThrows(IllegalArgumentException.class,()->Exp14ReaderMain.Input.parse("case1\twrite\tts\t"+SCOPE));
    }
}
