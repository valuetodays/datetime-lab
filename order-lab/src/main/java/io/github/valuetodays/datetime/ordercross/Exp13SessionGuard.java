package io.github.valuetodays.datetime.ordercross;

import java.sql.Connection;
import java.sql.SQLException;
import java.util.Arrays;
import java.util.Set;
import io.github.valuetodays.datetime.orderapi.Exp12Evidence;
import io.github.valuetodays.datetime.persistence.Evidence;

/** Business contract only. Global is observed, never a fixed business predicate. */
public final class Exp13SessionGuard {
    public static final String REJECTION = "EXP13_SESSION_CONTRACT";
    private static final Set<String> ZERO = Set.of("UTC", "GMT", "Z", "+00:00", "GMT+00:00", "Etc/UTC");
    private static final Set<String> MODES = Set.of("STRICT_TRANS_TABLES", "NO_ZERO_IN_DATE",
            "NO_ZERO_DATE", "ERROR_FOR_DIVISION_BY_ZERO", "NO_ENGINE_SUBSTITUTION");

    private Exp13SessionGuard() {}

    static boolean valid(String[] state) {
        if (state == null || state.length != 16 || Arrays.stream(state).anyMatch(java.util.Objects::isNull))
            return false;
        var modes = Arrays.asList(state[5].split(","));
        return ZERO.contains(state[3]) && ZERO.contains(state[7])
                && "UTC".equals(state[8]) && "true".equals(state[9])
                && "true".equals(state[10]) && state[11].contains("26.10.0")
                && "8.4.11".equals(state[12]) && "false".equals(state[13])
                && "true".equals(state[14]) && modes.containsAll(MODES)
                && !modes.contains("TIME_TRUNCATE_FRACTIONAL");
    }

    public static String[] inspect(Connection connection) throws SQLException {
        String[] state = Evidence.state(connection);
        Exp12Evidence.emit("STATE", String.join("|", state));
        if (!valid(state)) {
            Exp12Evidence.emit("GUARD", REJECTION, String.join("|", state));
            throw new SQLException(REJECTION, "08004");
        }
        return state;
    }

    static boolean isRejection(Throwable failure) {
        for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
            if (cause instanceof SQLException sql && REJECTION.equals(sql.getMessage())
                    && "08004".equals(sql.getSQLState())) return true;
            if (cause.getCause() == cause) break;
        }
        return false;
    }
}
