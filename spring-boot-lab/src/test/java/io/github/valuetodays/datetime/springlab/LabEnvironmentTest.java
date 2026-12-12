package io.github.valuetodays.datetime.springlab;

import org.junit.jupiter.api.Test;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.springlab.LabFixtures.*;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootVersion;
import org.springframework.core.SpringVersion;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.time.zone.ZoneRulesProvider;
import java.util.*;

@SpringBootTest
class LabEnvironmentTest {
    @Autowired ObjectMapper mapper;

    @Test
    void environment() {
        ZoneId actual = ZoneId.systemDefault();
        String expected = System.getProperty("lab.expectedTimeZone");
        assertEquals(actual, TimeZone.getDefault().toZoneId());
        if (expected != null) {
            assertEquals(ZoneId.of(expected), actual);
            assertEquals(expected, System.getProperty("user.timezone"));
        }
        System.out.println("[ENV] java=" + Runtime.version());
        System.out.println("[ENV] os=" + System.getProperty("os.name"));
        System.out.println("[ENV] user.timezone=" + System.getProperty("user.timezone"));
        System.out.println("[ENV] actual=" + actual + ", expected=" + expected);
        System.out.println("[ENV] locale=" + Locale.getDefault());
        System.out.println("[ENV] tzdb=" + ZoneRulesProvider.getVersions("Asia/Shanghai").lastKey());
        System.out.println("[ENV] TZ=" + System.getenv("TZ"));
        System.out.println("[ENV] boot=" + SpringBootVersion.getVersion());
        System.out.println("[ENV] spring=" + SpringVersion.getVersion());
        System.out.println("[ENV] jackson=" + mapper.version());
        System.out.println("[ENV] jackson-jsr310=" + new JavaTimeModule().version());
        System.out.println("[ENV] contractMapperZone=" + mapper.getSerializationConfig().getTimeZone().getID());
    }
}
