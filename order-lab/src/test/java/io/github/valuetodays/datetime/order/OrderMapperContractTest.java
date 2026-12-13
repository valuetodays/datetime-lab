package io.github.valuetodays.datetime.order;

import java.io.InputStream;
import java.time.LocalDate;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.LocalDateTypeHandler;
import com.baomidou.mybatisplus.core.MybatisConfiguration;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderMapperContractTest {
    @Test void explicitSettlementMapping() throws Exception {
        var configuration = new MybatisConfiguration();
        String resource = "mapper/OrderMapper.xml";
        try (InputStream in = getClass().getClassLoader().getResourceAsStream(resource)) {
            assertNotNull(in, resource);
            new XMLMapperBuilder(in, configuration, resource, configuration.getSqlFragments()).parse();
        }
        String ns = OrderMapper.class.getName() + ".";
        var row = new OrderRow();
        int writes = 0;
        for (String suffix : new String[]{"Ts", "Dt", "Us"}) {
            for (String method : new String[]{"insert", "pay", "badPay"}) {
                var mapped = configuration.getMappedStatement(ns + method + suffix);
                for (LocalDate date : new LocalDate[]{null, LocalDate.of(2027, 1, 1)}) {
                    row.settlement = date;
                    var params = mapped.getBoundSql(row).getParameterMappings().stream()
                            .filter(p -> p.getProperty().equals("settlement")).toList();
                    assertEquals(1, params.size(), mapped.getId());
                    var p = params.getFirst();
                    assertEquals(LocalDate.class, p.getJavaType(), mapped.getId());
                    assertEquals(JdbcType.DATE, p.getJdbcType(), mapped.getId());
                    assertEquals(LocalDateTypeHandler.class, p.getTypeHandler().getClass(), mapped.getId());
                }
                writes++;
            }
            var result = configuration.getMappedStatement(ns + "select" + suffix).getResultMaps()
                    .getFirst().getResultMappings().stream()
                    .filter(p -> "settlement".equals(p.getProperty())).toList();
            assertEquals(1, result.size());
            assertEquals("settlement_date", result.getFirst().getColumn());
            assertEquals(LocalDate.class, result.getFirst().getJavaType());
            assertEquals(JdbcType.DATE, result.getFirst().getJdbcType());
            assertEquals(LocalDateTypeHandler.class, result.getFirst().getTypeHandler().getClass());
        }
        assertEquals(9, writes);
    }
}
