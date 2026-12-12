package io.github.valuetodays.datetime.springlab;

import org.junit.jupiter.api.Test;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.springlab.LabFixtures.*;

import org.springframework.scheduling.support.CronTrigger;
import org.springframework.scheduling.support.SimpleTriggerContext;
import org.springframework.scheduling.Trigger;

class DefaultCronTest {
    @Test
    void a21_defaultTriggerFollowsSchedulerClock() {
        ZoneId zone = ZoneId.systemDefault();
        Clock defaultClock = Clock.fixed(T0, zone);
        Clock utcClock = Clock.fixed(T0, ZoneOffset.UTC);
        CronTrigger trigger = new CronTrigger(CRON);
        Instant actual = trigger.nextExecution(new SimpleTriggerContext(defaultClock));
        Instant expected = DEFAULT_NEXT.get(zone.getId());
        if (expected != null) {
            assertEquals(expected, actual);
        }
        assertNotNull(actual);
        assertTrue(actual.isAfter(T0));
        Instant utc = trigger.nextExecution(new SimpleTriggerContext(utcClock));
        assertEquals(UTC_NEXT, utc);
        control("A21", "schedulerDefaultZone", zone);
        control("A21", "defaultNext", actual);
        result("A21", "schedulerUtcNext", utc);
    }

    @Test
    void a21_actualScheduledRegistration() {
        ZoneId zone = ZoneId.systemDefault();
        Clock clock = Clock.fixed(T0, zone);
        Trigger registered = CronRegistration.capture(clock).get("defaultZoneTask");
        Instant actual = registered.nextExecution(new SimpleTriggerContext(clock));
        Instant expected = DEFAULT_NEXT.get(zone.getId());
        if (expected != null) {
            assertEquals(expected, actual);
        }
        control("A21", "registeredDefaultNext", actual);
        Clock utc = Clock.fixed(T0, ZoneOffset.UTC);
        Trigger registeredUtc = CronRegistration.capture(utc).get("defaultZoneTask");
        Instant utcNext = registeredUtc.nextExecution(new SimpleTriggerContext(utc));
        assertEquals(UTC_NEXT, utcNext);
        result("A21", "registeredSchedulerUtcNext", utcNext);
    }
}
