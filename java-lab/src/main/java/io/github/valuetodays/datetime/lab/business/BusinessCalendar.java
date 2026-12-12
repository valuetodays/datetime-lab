package io.github.valuetodays.datetime.lab.business;

import java.time.*;
import java.util.Objects;

/** Calendar operations explicitly use the business zone, not the Clock zone. */
public final class BusinessCalendar {
    private final Clock clock;
    private final ZoneId zone;

    public BusinessCalendar(Clock clock, ZoneId zone) {
        this.clock = Objects.requireNonNull(clock);
        this.zone = Objects.requireNonNull(zone);
    }

    public LocalDateTime currentLocalDateTime() {
        return LocalDateTime.ofInstant(clock.instant(), zone);
    }

    public LocalDate currentDate() {
        return currentLocalDateTime().toLocalDate();
    }

    public TimeRange currentDay() {
        return day(currentDate());
    }

    public TimeRange currentMonth() {
        return month(YearMonth.from(currentDate()));
    }

    public TimeRange currentYear() {
        return year(Year.from(currentDate()));
    }

    public TimeRange day(LocalDate date) {
        return range(date, date.plusDays(1));
    }

    public TimeRange month(YearMonth month) {
        return range(month.atDay(1), month.plusMonths(1).atDay(1));
    }

    public TimeRange year(Year year) {
        return range(year.atDay(1), year.plusYears(1).atDay(1));
    }

    private TimeRange range(LocalDate start, LocalDate end) {
        return new TimeRange(start.atStartOfDay(zone).toInstant(),
                end.atStartOfDay(zone).toInstant());
    }
}
