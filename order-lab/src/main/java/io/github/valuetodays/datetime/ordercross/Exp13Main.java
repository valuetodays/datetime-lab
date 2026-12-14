package io.github.valuetodays.datetime.ordercross;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Map;
import javax.sql.DataSource;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import io.github.valuetodays.datetime.lab.business.OrderTimeService;
import io.github.valuetodays.datetime.orderapi.*;
import io.github.valuetodays.datetime.persistence.Evidence;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.plugin.Interceptor;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;

@SpringBootApplication(scanBasePackageClasses = Exp13Main.class)
@MapperScan(basePackageClasses = Exp12OrderMapper.class, annotationClass = Mapper.class)
@Import({Exp12OrderService.class, OrderApiController.class, Exp12HttpEvidenceFilter.class,
         Exp12ApiExceptionHandler.class})
public class Exp13Main {
    @Bean(destroyMethod = "close")
    public HikariDataSource exp13PhysicalPool() {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(Evidence.URL);
        config.setDataSourceProperties(Evidence.props("K3"));
        config.setAutoCommit(false);
        config.setMaximumPoolSize(1);
        config.setMinimumIdle(0);
        config.setIdleTimeout(0);
        config.setMaxLifetime(0);
        config.setKeepaliveTime(0);
        config.setPoolName("exp13-cross");
        return new HikariDataSource(config);
    }

    @Bean @Primary
    public DataSource exp13DataSource(HikariDataSource exp13PhysicalPool) {
        return Exp13TraceDataSource.wrap(exp13PhysicalPool);
    }

    @Bean
    public ApplicationRunner exp13Environment(
            HikariDataSource exp13PhysicalPool,
            @Value("${exp13.initial-global}") String initialGlobal,
            @Value("${exp13.expected-jvm-zone}") String expectedJvmZone,
            @Value("${exp13.control-mode:none}") String mode) {
        return args -> {
            if (!java.util.Set.of("none", "isolation", "negative-writer").contains(mode))
                throw new IllegalArgumentException("invalid EXP13 control mode");
            Exp12Evidence.environment(initialGlobal, expectedJvmZone);
            try (var connection = exp13PhysicalPool.getConnection()) {
                String[] state = Exp13SessionGuard.inspect(connection);
                if (!initialGlobal.equals(state[2]))
                    throw new IllegalStateException("EXP13_INITIAL_GLOBAL_MISMATCH");
                Exp12Evidence.emit("BOOT", Long.toString(ProcessHandle.current().pid()),
                        mode, String.join("|", state),
                        Integer.toString(exp13PhysicalPool.getMaximumPoolSize()),
                        Long.toString(exp13PhysicalPool.getIdleTimeout()),
                        Long.toString(exp13PhysicalPool.getMaxLifetime()),
                        Long.toString(exp13PhysicalPool.getKeepaliveTime()));
            }
        };
    }

    @Bean
    public Interceptor exp13MappingEvidence() {
        return new Exp12MappingEvidence();
    }

    @Bean
    public Clock exp13Clock() {
        return Clock.fixed(Instant.parse("2026-12-31T17:30:00.123456Z"), ZoneId.of("UTC"));
    }

    @Bean
    public OrderTimeService exp13OrderTimeService(Clock exp13Clock) {
        return new OrderTimeService(exp13Clock, ZoneId.of("Asia/Shanghai"), Duration.ofMinutes(30));
    }

    public static void main(String[] args) {
        SpringApplication application = new SpringApplication(Exp13Main.class);
        application.setDefaultProperties(Map.of(
                "spring.main.banner-mode", "off",
                "server.address", "127.0.0.1",
                "logging.level.root", "ERROR",
                "spring.jackson.serialization.write-dates-as-timestamps", "false",
                "spring.jackson.time-zone", "UTC",
                "mybatis-plus.mapper-locations", "classpath:/mapper/exp12/Exp12OrderMapper.xml",
                "mybatis-plus.configuration.cache-enabled", "false",
                "mybatis-plus.configuration.local-cache-scope", "STATEMENT"));
        application.run(args);
    }
}
