package io.github.valuetodays.datetime.springlab;

import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.Trigger;
import org.springframework.scheduling.support.ScheduledMethodRunnable;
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
        if (!(task instanceof ScheduledMethodRunnable method)) {
            throw new IllegalStateException("Expected a scheduled method registration");
        }
        String name = method.getMethod().getName();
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
