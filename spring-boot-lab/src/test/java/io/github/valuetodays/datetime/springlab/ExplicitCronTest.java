package io.github.valuetodays.datetime.springlab;

import org.junit.jupiter.api.Test;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;
import static io.github.valuetodays.datetime.springlab.LabFixtures.*;

import org.springframework.scheduling.support.CronTrigger;
import org.springframework.scheduling.support.SimpleTriggerContext;
import org.springframework.scheduling.Trigger;
import java.util.List;

class ExplicitCronTest {
    @Test
    void a22_explicitBusinessZone() {
        CronTrigger trigger = new CronTrigger(CRON, BUSINESS);
        Instant first = null;
        Instant second = null;
        for (ZoneId zone : List.of(ZoneId.systemDefault(), ZoneOffset.UTC, BUSINESS)) {
            var context = new SimpleTriggerContext(Clock.fixed(T0, zone));
            first = trigger.nextExecution(context);
            assertEquals(SHANGHAI_NEXT, first);
            context.update(first, first, first);
            second = trigger.nextExecution(context);
            assertEquals(Instant.parse("2027-01-02T01:00:00Z"), second);
        }
        result("A22", "first", first);
        result("A22", "second", second);
        result("A22", "firstLocal", first.atZone(BUSINESS));
        Instant utc = new CronTrigger(CRON, ZoneOffset.UTC)
                .nextExecution(new SimpleTriggerContext(Clock.fixed(T0, BUSINESS)));
        assertEquals(UTC_NEXT, utc);
        control("A22", "explicitUtcNext", utc);
    }

    @Test
    void a22_actualScheduledRegistration() {
        for (ZoneId zone : List.of(ZoneId.systemDefault(), ZoneOffset.UTC, BUSINESS)) {
            Clock clock = Clock.fixed(T0, zone);
            Trigger registered = CronRegistration.capture(clock).get("businessZoneTask");
            assertEquals(SHANGHAI_NEXT, registered.nextExecution(new SimpleTriggerContext(clock)));
        }
        Clock clock = Clock.fixed(T0, ZoneId.systemDefault());
        Trigger registered = CronRegistration.capture(clock).get("businessZoneTask");
        var context = new SimpleTriggerContext(clock);
        Instant first = registered.nextExecution(context);
        context.update(first, first, first);
        Instant second = registered.nextExecution(context);
        assertEquals(SHANGHAI_NEXT, first);
        assertEquals(Instant.parse("2027-01-02T01:00:00Z"), second);
        result("A22", "registeredFirst", first);
        result("A22", "registeredSecond", second);
    }
}
