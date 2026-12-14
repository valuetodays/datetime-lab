package io.github.valuetodays.datetime.orderapi;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Map;
import java.util.Properties;
import javax.sql.DataSource;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import io.github.valuetodays.datetime.lab.business.OrderTimeService;
import io.github.valuetodays.datetime.persistence.Evidence;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.plugin.Interceptor;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@SpringBootApplication(scanBasePackageClasses = OrderApiMain.class)
@MapperScan(basePackageClasses = Exp12OrderMapper.class, annotationClass = Mapper.class)
public class OrderApiMain {
    @Bean(destroyMethod = "close")
    public HikariDataSource exp12PhysicalPool() {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(Evidence.URL);
        Properties properties = Evidence.props("K3");
        config.setDataSourceProperties(properties);
        config.setAutoCommit(false);
        config.setMaximumPoolSize(2);
        config.setMinimumIdle(0);
        config.setPoolName("exp12-http");
        return new HikariDataSource(config);
    }

    @Bean
    @Primary
    public DataSource exp12DataSource(
            HikariDataSource exp12PhysicalPool,
            @Value("$" + "{exp12.expected-global:+00:00}") String expectedGlobal) {
        return Exp12TraceDataSource.wrap(exp12PhysicalPool, expectedGlobal);
    }

    @Bean
    public ApplicationRunner exp12Environment(
            @Value("$" + "{exp12.expected-global:+00:00}") String expectedGlobal,
            @Value("$" + "{exp12.expected-jvm-zone:}") String expectedJvmZone) {
        return args -> Exp12Evidence.environment(expectedGlobal, expectedJvmZone);
    }

    @Bean
    public Interceptor exp12MappingEvidence() {
        return new Exp12MappingEvidence();
    }

    @Bean
    public Clock exp12Clock(
            @Value("$" + "{exp12.created-at:2026-12-31T17:30:00.123456Z}") String createdAt) {
        return Clock.fixed(Instant.parse(createdAt), ZoneId.of("UTC"));
    }

    @Bean
    public ZoneId exp12BusinessTimeZone() {
        return ZoneId.of("Asia/Shanghai");
    }

    @Bean
    public OrderTimeService exp12OrderTimeService(Clock exp12Clock, ZoneId exp12BusinessTimeZone) {
        return new OrderTimeService(exp12Clock, exp12BusinessTimeZone, Duration.ofMinutes(30));
    }

    public static void main(String[] args) {
        SpringApplication application = new SpringApplication(OrderApiMain.class);
        application.setDefaultProperties(Map.of(
                "spring.main.banner-mode", "off",
                "server.address", "127.0.0.1",
                "logging.level.root", "ERROR",
                "spring.jackson.serialization.write-dates-as-timestamps", "false",
                "spring.jackson.time-zone", "UTC",
                "mybatis-plus.mapper-locations", "classpath*:/mapper/**/*.xml",
                "mybatis-plus.configuration.cache-enabled", "false",
                "mybatis-plus.configuration.local-cache-scope", "STATEMENT"));
        application.run(args);
    }
}
