package io.github.valuetodays.datetime.ordercross;

import java.sql.SQLException;
import org.junit.jupiter.api.Test;
import org.springframework.transaction.CannotCreateTransactionException;
import static org.junit.jupiter.api.Assertions.*;

class Exp13SessionGuardTest {
    private static String[] state() {
        return new String[]{"10", "uuid", "+08:00", "+00:00", "UTC",
                "ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION",
                "lab_exp10@%", "UTC", "UTC", "true", "true", "mysql-connector-j-26.10.0",
                "8.4.11", "false", "true", "false"};
    }

    @Test void globalIsNotBusinessPredicate() {
        for (String global : new String[]{"+00:00", "+08:00", "-05:00", "SYSTEM"}) {
            String[] s = state(); s[2] = global;
            assertTrue(Exp13SessionGuard.valid(s), global);
        }
    }

    @Test void sessionAndCachedConversionMustBothBeUtc() {
        String[] s = state(); s[3] = "+05:30";
        assertFalse(Exp13SessionGuard.valid(s));
        s = state(); s[7] = "GMT-05:00";
        assertFalse(Exp13SessionGuard.valid(s));
        s = state(); s[3] = "UTC"; s[7] = "GMT";
        assertTrue(Exp13SessionGuard.valid(s));
    }

    @Test void propertiesAndPrecisionAreContract() {
        for (int index : new int[]{8, 9, 10, 11, 12, 13, 14}) {
            String[] s = state(); s[index] = "WRONG";
            assertFalse(Exp13SessionGuard.valid(s), "property " + index);
        }
        String[] s = state(); s[5] += ",TIME_TRUNCATE_FRACTIONAL";
        assertFalse(Exp13SessionGuard.valid(s));
        assertFalse(Exp13SessionGuard.valid(new String[16]));
    }

    @Test void onlySpecificGuardExceptionIsNegative() {
        assertTrue(Exp13SessionGuard.isRejection(new CannotCreateTransactionException(
                "wrapper", new SQLException(Exp13SessionGuard.REJECTION, "08004"))));
        assertFalse(Exp13SessionGuard.isRejection(new CannotCreateTransactionException(
                "wrapper", new SQLException("unrelated network error", "08004"))));
        assertFalse(Exp13SessionGuard.isRejection(new SQLException(Exp13SessionGuard.REJECTION, "HY000")));
    }
}
