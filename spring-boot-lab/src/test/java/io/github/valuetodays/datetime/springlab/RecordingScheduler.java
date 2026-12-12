package io.github.valuetodays.datetime.springlab;

import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.Trigger;
import org.springframework.scheduling.support.CronTrigger;
import java.time.*;
import java.util.*;
import java.util.concurrent.ScheduledFuture;

/** Records Spring's actual scheduling registrations without running any task. */
final class RecordingScheduler implements TaskScheduler {
    private final Clock clock;
    private final Map<String, Trigger> triggers = new LinkedHashMap<>();
    RecordingScheduler(Clock clock) { this.clock = clock; }

    @Override public Clock getClock() { return clock; }

    @Override public ScheduledFuture<?> schedule(Runnable task, Trigger trigger) {
        // Spring Framework 6.2 Task wraps the original ScheduledMethodRunnable
        // in OutcomeTrackingRunnable, which delegates toString() to it.
        // ScheduledMethodRunnable.toString() uses declaring class + method name.
        // Match the full known signature rather than relying on registration order
        // or reflecting into Spring's private wrapper.
        String signature = task.toString();
        String prefix = BusinessSchedule.class.getName() + ".";
        String name;
        if (signature.equals(prefix + "defaultZoneTask")) {
            name = "defaultZoneTask";
        } else if (signature.equals(prefix + "businessZoneTask")) {
            name = "businessZoneTask";
        } else {
            throw new IllegalStateException("Unexpected scheduled method: " + signature
                    + " (" + task.getClass().getName() + ")");
        }
        if (!(trigger instanceof CronTrigger cron) || !LabFixtures.CRON.equals(cron.getExpression())) {
            throw new IllegalStateException("Unexpected cron trigger for " + signature + ": " + trigger);
        }
        LabFixtures.control("A21", "registration." + name + ".runnableType", task.getClass().getName());
        LabFixtures.control("A21", "registration." + name + ".expression", cron.getExpression());
        if (triggers.putIfAbsent(name, trigger) != null) {
            throw new IllegalStateException("Duplicate task: " + name);
        }
        // The registrar accepts a null future for a task that will not execute.
        return null;
    }

    Map<String, Trigger> triggers() { return Map.copyOf(triggers); }

    @Override public ScheduledFuture<?> schedule(Runnable task, Instant start) { throw unexpected(); }
    @Override public ScheduledFuture<?> scheduleAtFixedRate(Runnable task, Instant start, Duration period) { throw unexpected(); }
    @Override public ScheduledFuture<?> scheduleAtFixedRate(Runnable task, Duration period) { throw unexpected(); }
    @Override public ScheduledFuture<?> scheduleWithFixedDelay(Runnable task, Instant start, Duration delay) { throw unexpected(); }
    @Override public ScheduledFuture<?> scheduleWithFixedDelay(Runnable task, Duration delay) { throw unexpected(); }

    private UnsupportedOperationException unexpected() {
        return new UnsupportedOperationException("This experiment registers cron tasks only");
    }
}
