package io.github.valuetodays.datetime.ordercross;

import java.net.InetAddress;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Arrays;
import java.util.Map;
import com.zaxxer.hikari.HikariDataSource;
import jakarta.servlet.http.HttpServletRequest;
import io.github.valuetodays.datetime.lab.business.OrderTimeService;
import io.github.valuetodays.datetime.orderapi.Exp12Evidence;
import io.github.valuetodays.datetime.persistence.Evidence;
import io.github.valuetodays.datetime.persistence.Handlers;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.*;

/** Local experiment only. No arbitrary SQL, no control path in the normal mode. */
@RestController
@RequestMapping("/internal/exp13")
public class Exp13SessionControl {
    private final HikariDataSource pool;
    private final String mode;
    private final OrderTimeService service;

    public Exp13SessionControl(HikariDataSource exp13PhysicalPool,
            @Value("${exp13.control-mode:none}") String mode, OrderTimeService service) {
        this.pool = exp13PhysicalPool;
        this.mode = mode;
        this.service = service;
    }

    private void require(HttpServletRequest request, String requiredMode) throws Exception {
        if (!requiredMode.equals(mode) || !InetAddress.getByName(request.getRemoteAddr()).isLoopbackAddress())
            throw new IllegalArgumentException("EXP13_CONTROL_DISABLED");
    }

    private static String[] record(Connection connection, String action) throws SQLException {
        String[] state = Evidence.state(connection);
        Exp12Evidence.emit("CONTROL", action, String.join("|", state));
        return state;
    }

    @PostMapping("/state")
    public synchronized Map<String, Object> state(HttpServletRequest request) throws Exception {
        require(request, "isolation");
        try (Connection connection = pool.getConnection()) {
            return Map.of("state", Arrays.asList(record(connection, "STATE")));
        }
    }

    @PostMapping("/pollute")
    public synchronized Map<String, Object> pollute(HttpServletRequest request) throws Exception {
        require(request, "isolation");
        try (Connection connection = pool.getConnection()) {
            String[] before = record(connection, "POLLUTE_BEFORE");
            if (!Exp13SessionGuard.valid(before)) throw new IllegalStateException("EXP13_POLLUTE_PRECONDITION");
            try (var statement = connection.createStatement()) {
                statement.execute("SET SESSION time_zone='+05:30'");
            }
            connection.commit();
            String[] after = record(connection, "POLLUTE_AFTER");
            if (!before[0].equals(after[0]) || !before[1].equals(after[1])
                    || !"+05:30".equals(after[3]) || !before[7].equals(after[7])
                    || Exp13SessionGuard.valid(after)) throw new IllegalStateException("EXP13_POLLUTE_STATE");
            return Map.of("before", Arrays.asList(before), "after", Arrays.asList(after));
        }
    }

    @PostMapping("/rebuild")
    public synchronized Map<String, Object> rebuild(HttpServletRequest request) throws Exception {
        require(request, "isolation");
        String[] before;
        try (Connection connection = pool.getConnection()) {
            before = record(connection, "REBUILD_BEFORE");
        }
        pool.getHikariPoolMXBean().softEvictConnections();
        try (Connection connection = pool.getConnection()) {
            String[] after = record(connection, "REBUILD_AFTER");
            if (before[0].equals(after[0]) || !before[1].equals(after[1])
                    || !Exp13SessionGuard.valid(after)) throw new IllegalStateException("EXP13_REBUILD_STATE");
            return Map.of("before", Arrays.asList(before), "after", Arrays.asList(after));
        }
    }

    public record NegativeOrder(String orderId) {}

    /** Intentionally wrong write in an explicitly enabled, isolated experiment path only. */
    @PostMapping("/negative-write")
    public synchronized Map<String, Object> negativeWrite(
            HttpServletRequest request, @RequestBody NegativeOrder body) throws Exception {
        require(request, "negative-writer");
        if (body.orderId() == null || !body.orderId().matches("EXP13-[A-Za-z0-9_-]+-NEG01"))
            throw new IllegalArgumentException("EXP13_NEGATIVE_KEY_REQUIRED");
        var order = service.create(body.orderId());
        try (Connection physical = pool.getConnection()) {
            String[] before = record(physical, "NEG_BEFORE");
            if (!Exp13SessionGuard.valid(before)) throw new IllegalStateException("EXP13_NEG_PRECONDITION");
            try (var statement = physical.createStatement()) {
                statement.execute("SET SESSION time_zone='-05:00'");
            }
            String[] after = record(physical, "NEG_AFTER");
            if (!before[0].equals(after[0]) || !before[1].equals(after[1])
                    || !"-05:00".equals(after[3]) || !before[7].equals(after[7])
                    || Exp13SessionGuard.valid(after)) throw new IllegalStateException("EXP13_NEG_STATE");
            // Trace the real driver calls, but deliberately bypass only the guard here.
            Connection traced = Exp13TraceDataSource.wrapConnection(physical);
            try (var statement = traced.prepareStatement(
                    "INSERT INTO exp12_order_ts(order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone) VALUES (?,?,?,?,?,?)")) {
                var handler = new Handlers.TimestampInstant();
                statement.setString(1, order.orderId());
                handler.setNonNullParameter(statement, 2, order.createdAt(), org.apache.ibatis.type.JdbcType.TIMESTAMP);
                handler.setNonNullParameter(statement, 3, order.expiredAt(), org.apache.ibatis.type.JdbcType.TIMESTAMP);
                statement.setNull(4, Types.TIMESTAMP);
                statement.setNull(5, Types.DATE);
                statement.setString(6, order.businessTimeZone().getId());
                if (statement.executeUpdate() != 1) throw new IllegalStateException("EXP13_NEG_INSERT_COUNT");
                traced.commit();
            } catch (Exception failure) {
                traced.rollback();
                throw failure;
            }
            return Map.of("orderId", order.orderId(), "status", "NEGATIVE_WRITTEN",
                    "state", Arrays.asList(after));
        }
    }
}
