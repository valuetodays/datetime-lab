package io.github.valuetodays.datetime.persistence;

import java.sql.Timestamp;
import java.time.*;
import java.util.Date;
import org.apache.ibatis.type.TypeHandler;

/** Fixed path identities. Inputs contain no expected outputs. */
public enum Paths {
    W01("v_instant", Instant.class), W02("v_timestamp", Timestamp.class),
    W03("v_date", Date.class), W04("v_offset", OffsetDateTime.class),
    W05("v_zoned", ZonedDateTime.class), W06("v_local", LocalDateTime.class),
    W07("v_day", LocalDate.class), W08("v_time", LocalTime.class), W09("v_long", Long.class),
    H01("h_timestamp", Instant.class, Handlers.TimestampInstant.class),
    H02("h_calendar", Instant.class, Handlers.CalendarInstant.class),
    H03("h_datetime", Instant.class, Handlers.UtcDatetime.class),
    H04("h_millis", Instant.class, Handlers.EpochMillis.class),
    H05("h_micros", Instant.class, Handlers.EpochMicros.class),
    H06("h_business", LocalDateTime.class, Handlers.BusinessLocal.class);
    public final String column;
    public final Class<?> type;
    public final Class<? extends TypeHandler<?>> handler;
    Paths(String column, Class<?> type) { this(column,type,null); }
    Paths(String column, Class<?> type, Class<? extends TypeHandler<?>> handler) {
        this.column=column; this.type=type; this.handler=handler;
    }
    public Object input(String sample) {
        Instant t=Instant.parse(sample);
        if(this==W01||this==H01||this==H02||this==H03||this==H04||this==H05)return t;
        ZonedDateTime b=t.atZone(ZoneId.of("Asia/Shanghai"));
        return switch(this) {
            case W02 -> Timestamp.from(t);
            case W03 -> Date.from(t);
            case W04 -> b.toOffsetDateTime();
            case W05 -> b;
            case W06,H06 -> b.toLocalDateTime();
            case W07 -> b.toLocalDate();
            case W08 -> b.toLocalTime();
            case W09 -> t.toEpochMilli();
            default -> t;
        };
    }
}
