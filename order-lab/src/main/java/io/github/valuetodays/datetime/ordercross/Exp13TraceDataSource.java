package io.github.valuetodays.datetime.ordercross;

import io.github.valuetodays.datetime.orderapi.Exp12Evidence;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLWarning;
import java.util.Calendar;
import java.util.StringJoiner;
import javax.sql.DataSource;
import com.mysql.cj.jdbc.ClientPreparedStatement;
import io.github.valuetodays.datetime.persistence.Evidence;

/** EXP-13 JDBC trace proxy (adapted from the frozen EXP-12 proxy). It records the actual driver calls without changing arguments. */
public final class Exp13TraceDataSource {
    private Exp13TraceDataSource() {}

    public static DataSource wrap(DataSource delegate) {
        return (DataSource) Proxy.newProxyInstance(
                DataSource.class.getClassLoader(),
                new Class<?>[]{DataSource.class},
                (proxy, method, args) -> {
                    if (method.getName().equals("equals")) return proxy == args[0];
                    if (method.getName().equals("hashCode")) return System.identityHashCode(proxy);
                    Object result = invoke(delegate, method, args);
                    if (result instanceof Connection connection && method.getName().equals("getConnection")) {
                        try {
                            Exp13SessionGuard.inspect(connection);
                            return wrapConnection(connection);
                        } catch (Throwable failure) {
                            try { connection.close(); } catch (Throwable closeFailure) {
                                failure.addSuppressed(closeFailure);
                            }
                            throw failure;
                        }
                    }
                    return result;
                });
    }

    static Connection wrapConnection(Connection target) {
        return (Connection) Proxy.newProxyInstance(
                Connection.class.getClassLoader(),
                new Class<?>[]{Connection.class},
                (proxy, method, args) -> {
                    String name = method.getName();
                    if (name.equals("equals")) return proxy == args[0];
                    if (name.equals("hashCode")) return System.identityHashCode(proxy);
                    Object result = invoke(target, method, args);
                    if (name.equals("commit") || name.equals("rollback")) {
                        Exp12Evidence.emit("TX", name.toUpperCase(), Exp12Evidence.currentCase());
                    }
                    if (name.equals("prepareStatement") && result instanceof PreparedStatement statement) {
                        Exp12Evidence.emit("SQL", String.valueOf(args[0]));
                        return wrapPrepared(statement);
                    }
                    return result;
                });
    }

    private static PreparedStatement wrapPrepared(PreparedStatement target) {
        return (PreparedStatement) Proxy.newProxyInstance(
                PreparedStatement.class.getClassLoader(),
                new Class<?>[]{PreparedStatement.class},
                (proxy, method, args) -> {
                    String name = method.getName();
                    if (name.equals("equals")) return proxy == args[0];
                    if (name.equals("hashCode")) return System.identityHashCode(proxy);
                    Object result = invoke(target, method, args);
                    if (name.startsWith("set") && args != null && args.length >= 2
                            && args[0] instanceof Integer index) {
                        String mysqlType = "<UNAVAILABLE>";
                        try {
                            mysqlType = target.unwrap(ClientPreparedStatement.class)
                                    .getQueryBindings().getBindValues()[index - 1].getMysqlType().name();
                        } catch (RuntimeException ignored) {
                            // The real method call remains authoritative; the missing diagnostic is visible.
                        }
                        String calendarZone = args.length > 2 && args[2] instanceof Calendar calendar
                                ? calendar.getTimeZone().getID() : "-";
                        Exp12Evidence.emit("BIND",
                                name,
                                signature(method.getParameterTypes()),
                                Integer.toString(index),
                                Evidence.cls(args[1]),
                                Evidence.norm(args[1]),
                                mysqlType,
                                calendarZone);
                    }
                    if (name.startsWith("execute")) {
                        SQLWarning warning = target.getWarnings();
                        Exp12Evidence.emit("EXEC",
                                name,
                                target.unwrap(ClientPreparedStatement.class).getClass().getName(),
                                warning == null ? "-" : Evidence.diagnostics(warning),
                                result == null ? "<VOID>" : String.valueOf(result));
                    }
                    if (result instanceof ResultSet resultSet) {
                        return wrapResultSet(resultSet);
                    }
                    return result;
                });
    }

    private static ResultSet wrapResultSet(ResultSet target) {
        return (ResultSet) Proxy.newProxyInstance(
                ResultSet.class.getClassLoader(),
                new Class<?>[]{ResultSet.class},
                (proxy, method, args) -> {
                    String name = method.getName();
                    if (name.equals("equals")) return proxy == args[0];
                    if (name.equals("hashCode")) return System.identityHashCode(proxy);
                    Object result = invoke(target, method, args);
                    if (name.equals("next")) {
                        Exp12Evidence.emit("READ", "next", String.valueOf(result));
                    } else if (name.equals("wasNull")) {
                        Exp12Evidence.emit("READ", "wasNull", String.valueOf(result));
                    } else if (name.startsWith("get") && !name.equals("getMetaData")
                            && !name.equals("getStatement") && args != null && args.length > 0) {
                        Exp12Evidence.emit("READ",
                                name,
                                String.valueOf(args[0]),
                                Evidence.cls(result),
                                Evidence.norm(result),
                                Evidence.raw(result),
                                args.length > 1 && args[1] instanceof Class<?> type ? type.getName() : "-");
                    }
                    return result;
                });
    }

    private static String signature(Class<?>[] types) {
        StringJoiner joiner = new StringJoiner(",");
        for (Class<?> type : types) joiner.add(type.getName());
        return joiner.toString();
    }

    private static Object invoke(Object target, java.lang.reflect.Method method, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException exception) {
            throw exception.getCause();
        }
    }
}
