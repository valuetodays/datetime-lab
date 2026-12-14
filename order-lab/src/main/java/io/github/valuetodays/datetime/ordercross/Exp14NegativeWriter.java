package io.github.valuetodays.datetime.ordercross;

import io.github.valuetodays.datetime.lab.business.OrderTimeService;
import io.github.valuetodays.datetime.orderapi.Exp12Evidence;
import io.github.valuetodays.datetime.persistence.Evidence;
import io.github.valuetodays.datetime.persistence.Handlers;
import org.apache.ibatis.type.JdbcType;
import java.sql.*;
import java.time.*;

/** Dedicated EXP-14 NEG-02 process; package access only to the frozen trace wrapper.
 * No controller, no reusable unguarded DataSource, never writes a positive order. */
public final class Exp14NegativeWriter {
    private Exp14NegativeWriter() {}
    public static void main(String[] args) throws Exception {
        if(args.length!=2 || !args[0].matches("EXP14-[A-Za-z0-9-]+-NEG-ts-N1") || args[0].length()>128
                || !args[1].matches("[A-Za-z0-9_./-]+"))
            throw new IllegalArgumentException("usage: Exp14NegativeWriter EXP14-...-NEG-ts-N1 caseId");
        Exp12Evidence.environment("+00:00","UTC");
        var service=new OrderTimeService(Clock.fixed(Instant.parse("2026-12-31T17:30:00.123456Z"),ZoneOffset.UTC),
                ZoneId.of("Asia/Shanghai"),Duration.ofMinutes(30));
        var order=service.markPaid(service.create(args[0]),Instant.parse("2026-12-31T17:45:00.654321Z"));
        Exp12Evidence.begin(args[1]);
        try(var physical=DriverManager.getConnection(Evidence.URL,Evidence.props("K3"))) {
            physical.setAutoCommit(false);
            var before=Exp13SessionGuard.inspect(physical);
            if(!"+00:00".equals(before[2]) || !"UTC".equals(before[4])) throw new IllegalStateException("EXP14_NEG_INITIAL_ENV");
            Exp12Evidence.emit("EXP14_NEG_BEFORE",Long.toString(ProcessHandle.current().pid()),String.join("|",before));
            try(var s=physical.createStatement()) {s.execute("SET SESSION time_zone='-05:00'");}
            var after=Evidence.state(physical);
            Exp12Evidence.emit("EXP14_NEG_AFTER",String.join("|",after));
            if(!before[0].equals(after[0]) || !before[1].equals(after[1]) || !before[7].equals(after[7])
                    || !"+00:00".equals(after[2]) || !"-05:00".equals(after[3]) || Exp13SessionGuard.valid(after))
                throw new IllegalStateException("EXP14_NEG_STATE");
            try {
                Exp13SessionGuard.inspect(physical);
                throw new IllegalStateException("EXP14_NEG_GUARD_ACCEPTED");
            } catch(SQLException ex) {
                if(!Exp13SessionGuard.isRejection(ex)) throw ex;
                Exp12Evidence.emit("EXP14_NEG_GUARD_REJECTED",ex.getMessage(),ex.getSQLState());
            }
            // The deliberate bypass is confined to this process and this one scoped INSERT.
            var traced=Exp13TraceDataSource.wrapConnection(physical);
            try(var statement=traced.prepareStatement("INSERT INTO exp12_order_ts(order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone) VALUES (?,?,?,?,?,?)")) {
                var handler=new Handlers.TimestampInstant();
                statement.setString(1,order.orderId());
                handler.setNonNullParameter(statement,2,order.createdAt(),JdbcType.TIMESTAMP);
                handler.setNonNullParameter(statement,3,order.expiredAt(),JdbcType.TIMESTAMP);
                handler.setNonNullParameter(statement,4,order.paidAt(),JdbcType.TIMESTAMP);
                statement.setObject(5,service.settlementDate(order).orElseThrow());
                statement.setString(6,order.businessTimeZone().getId());
                if(statement.executeUpdate()!=1 || statement.getWarnings()!=null) throw new SQLException("EXP14_NEG_INSERT");
                traced.commit();
                Exp12Evidence.emit("EXP14_NEG_WRITTEN",order.orderId(),order.createdAt().toString(),order.expiredAt().toString(),order.paidAt().toString());
            } catch(Exception failure) {
                traced.rollback();
                throw failure;
            }
        } finally { Exp12Evidence.end(); }
    }
}
