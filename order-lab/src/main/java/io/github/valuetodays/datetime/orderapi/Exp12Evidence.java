package io.github.valuetodays.datetime.orderapi;

import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.SQLException;
import java.time.ZoneId;
import java.time.zone.ZoneRulesProvider;
import java.util.Base64;
import java.util.Objects;
import java.util.StringJoiner;
import io.github.valuetodays.datetime.persistence.Evidence;

/** EXP-12-only evidence stream. Historical EXP-10 evidence remains untouched. */
public final class Exp12Evidence {
    private static final ThreadLocal<String> CASE = new ThreadLocal<>();

    private Exp12Evidence() {}

    public static void begin(String caseId) {
        if (CASE.get() != null) throw new IllegalStateException("nested EXP-12 request");
        CASE.set(caseId == null || caseId.isBlank() ? "UNSCOPED" : caseId);
    }

    public static void end() {
        CASE.remove();
    }

    public static String currentCase() {
        return CASE.get() == null ? "UNSCOPED" : CASE.get();
    }

    public static void emit(String kind, String... fields) {
        StringJoiner line = new StringJoiner("\t");
        line.add("EXP12").add(kind);
        String key = CASE.get();
        if (key != null) line.add(encode(key));
        for (String field : fields) line.add(encode(Objects.requireNonNull(field)));
        System.out.println(line);
    }

    public static void environment(String expectedGlobal, String expectedJvmZone) {
        String actualJvmZone = ZoneId.systemDefault().getId();
        emit("ENV",
                actualJvmZone,
                System.getProperty("user.timezone", "<UNSET>"),
                System.getProperty("java.runtime.version", "<UNSET>"),
                System.getProperty("java.vendor", "<UNSET>"),
                ZoneRulesProvider.getVersions("UTC").lastKey(),
                expectedGlobal,
                expectedJvmZone);
        if (expectedJvmZone != null && !expectedJvmZone.isBlank()
                && !expectedJvmZone.equals(actualJvmZone)) {
            throw new IllegalStateException("EXP12_JVM_ZONE_MISMATCH expected="
                    + expectedJvmZone + " actual=" + actualJvmZone);
        }
    }

    public static String[] inspect(Connection connection, String expectedGlobal) throws SQLException {
        String[] state = Evidence.state(connection);
        emit("STATE", String.join("|", state));
        boolean sessionUtc = zeroOffset(state[3]) && zeroOffset(state[7]);
        boolean strictMode = state[5].contains("STRICT_TRANS_TABLES")
                && state[5].contains("NO_ZERO_DATE")
                && state[5].contains("ERROR_FOR_DIVISION_BY_ZERO")
                && state[5].contains("NO_ENGINE_SUBSTITUTION");
        boolean valid = sessionUtc
                && expectedGlobal.equals(state[2])
                && "UTC".equals(state[4])
                && "UTC".equals(state[8])
                && "true".equals(state[9])
                && "true".equals(state[10])
                && "false".equals(state[13])
                && "true".equals(state[14])
                && state[11].contains("26.10.0")
                && state[12].contains("8.4.11")
                && strictMode;
        if (!valid) {
            throw new SQLException("EXP12_SESSION_CONTRACT: " + String.join("|", state));
        }
        return state;
    }

    private static boolean zeroOffset(String value) {
        return "UTC".equalsIgnoreCase(value)
                || "GMT".equalsIgnoreCase(value)
                || "Z".equals(value)
                || "+00:00".equals(value)
                || "GMT+00:00".equals(value);
    }

    private static String encode(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
