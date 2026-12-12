package io.github.valuetodays.datetime.springlab;

import org.springframework.boot.test.util.TestPropertyValues;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.scheduling.Trigger;
import java.time.Clock;
import java.util.Map;
import java.util.Set;
import static org.junit.jupiter.api.Assertions.assertEquals;

final class CronRegistration {
    static Map<String, Trigger> capture(Clock clock) {
        try (var context = new AnnotationConfigApplicationContext()) {
            TestPropertyValues.of("lab.scheduling.enabled=true").applyTo(context);
            RecordingScheduler recorder = new RecordingScheduler(clock);
            context.registerBean("taskScheduler", RecordingScheduler.class, () -> recorder);
            context.register(ScheduleConfiguration.class);
            context.refresh();
            var triggers = recorder.triggers();
            assertEquals(Set.of("defaultZoneTask", "businessZoneTask"), triggers.keySet());
            return triggers;
        }
    }
}
