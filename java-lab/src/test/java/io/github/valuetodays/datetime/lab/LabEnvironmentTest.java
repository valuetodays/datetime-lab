package io.github.valuetodays.datetime.lab;

import org.junit.jupiter.api.Test;

import java.time.ZoneId;
import java.util.TimeZone;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class LabEnvironmentTest {

    @Test
    void testRuntimeEnvironment() {
        assertTrue(Runtime.version().feature() >= 21, "Java 21 or later is required");

        ZoneId actual = ZoneId.systemDefault();
        assertEquals(TimeZone.getDefault().toZoneId(), actual);

        String expected = System.getProperty("lab.expectedTimeZone");
        if (expected != null) {
            assertEquals(ZoneId.of(expected), actual,
                    "The forked test JVM must use the requested default time zone");
        }

        System.out.printf("Java: %s, user.timezone: %s, JVM zone: %s, expected: %s%n",
                Runtime.version(), System.getProperty("user.timezone"), actual,
                expected == null ? "(not specified)" : expected);
    }
}
