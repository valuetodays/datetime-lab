package io.github.valuetodays.datetime.lab;

import org.junit.jupiter.api.Test;

import java.time.*;
import java.util.*;

import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.lab.TimeFixtures.*;

import java.time.zone.ZoneRulesProvider;

class JvmDefaultTimeZoneTest {
    @Test
    void a01_defaultTimeZoneAndRules() {
        String expected = System.getProperty("lab.expectedTimeZone");
        ZoneId actual = defaultZone();
        assertEquals(actual, TimeZone.getDefault().toZoneId());
        if (expected != null) {
            assertEquals(ZoneId.of(expected), actual);
            assertEquals(expected, System.getProperty("user.timezone"));
        }

        assertEquals(expectedDefaultOffset(), actual.getRules().getOffset(FIXED));
        ZoneOffset summer = actual.getRules().getOffset(SUMMER);
        assertEquals(SUMMER_OFFSETS.getOrDefault(actual.getId(), summer), summer);

        observe("A01", "Java", Runtime.version());
        observe("A01", "OS", System.getProperty("os.name"));
        observe("A01", "TZ environment", System.getenv("TZ"));
        observe("A01", "user.timezone", System.getProperty("user.timezone"));
        observe("A01", "TimeZone.getDefault", TimeZone.getDefault().getID());
        observe("A01", "ZoneId.systemDefault", actual);
        observe("A01", "expected", expected == null ? "(not specified)" : expected);
        observe("A01", "locale", Locale.getDefault());
        observe("A01", "tzdb (Asia/Shanghai)", ZoneRulesProvider.getVersions("Asia/Shanghai").lastKey());
        observe("A01", "winter offset", actual.getRules().getOffset(FIXED));
        observe("A01", "summer offset", summer);
    }
}
