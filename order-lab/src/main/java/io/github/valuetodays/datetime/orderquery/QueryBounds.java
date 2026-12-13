package io.github.valuetodays.datetime.orderquery;

import java.math.BigInteger;
import java.time.*;
import io.github.valuetodays.datetime.lab.business.BusinessCalendar;
import io.github.valuetodays.datetime.lab.business.TimeRange;

public final class QueryBounds {
    private QueryBounds() {}
    public static void validate(Instant start,Instant end) {
        if(start==null||end==null)throw new IllegalArgumentException("RANGE_REQUIRED");
        if(end.isBefore(start))throw new IllegalArgumentException("RANGE_REVERSED");
        if(start.getNano()%1000!=0||end.getNano()%1000!=0)
            throw new IllegalArgumentException("PRECISION_UNSUPPORTED");
    }
    public static TimeRange period(String kind,String label,ZoneId zone) {
        var calendar=new BusinessCalendar(Clock.fixed(Instant.EPOCH,ZoneOffset.UTC),zone);
        return switch(kind) {
            case "day" -> calendar.day(LocalDate.parse(label));
            case "month" -> calendar.month(YearMonth.parse(label));
            case "year" -> calendar.year(Year.parse(label));
            default -> throw new IllegalArgumentException("INVALID_PERIOD");
        };
    }
    public record Dates(LocalDate start,LocalDate end) {}
    public static Dates dates(String kind,String label) {
        return switch(kind) {
            case "day" -> {var d=LocalDate.parse(label);yield new Dates(d,d.plusDays(1));}
            case "month" -> {var m=YearMonth.parse(label);yield new Dates(m.atDay(1),m.plusMonths(1).atDay(1));}
            case "year" -> {var y=Year.parse(label);yield new Dates(y.atDay(1),y.plusYears(1).atDay(1));}
            default -> throw new IllegalArgumentException("INVALID_PERIOD");
        };
    }
    /** Explicit supplemental conversion only; never called by strict events(). */
    public static long ceilMicros(Instant t) {
        return BigInteger.valueOf(t.getEpochSecond()).multiply(BigInteger.valueOf(1_000_000L))
                .add(BigInteger.valueOf((t.getNano()+999L)/1000L)).longValueExact();
    }
    public static Instant fromMicros(long t) {
        return Instant.ofEpochSecond(Math.floorDiv(t,1_000_000L),Math.floorMod(t,1_000_000L)*1000L);
    }
}
