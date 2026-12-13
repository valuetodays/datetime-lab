package io.github.valuetodays.datetime.orderquery;

import java.time.*;
import java.util.Objects;

/** Explicit parameter carrier; endpoint types are asserted by the caller and XML mapping. */
public final class QueryRequest {
    public final String pattern, zoneFilter;
    public final Object start, end;

    private QueryRequest(String pattern, String zoneFilter, Object start, Object end) {
        // Internal scope only; no user-supplied LIKE wildcards. Exactly one trailing wildcard.
        if (pattern == null || !pattern.matches("[A-Za-z0-9-]+-%"))
            throw new IllegalArgumentException("INVALID_SCOPE");
        if (zoneFilter != null) ZoneId.of(zoneFilter);
        this.pattern=pattern; this.zoneFilter=zoneFilter; this.start=start; this.end=end;
    }
    public static QueryRequest events(String pattern,String zone,Instant start,Instant end) {
        QueryBounds.validate(start,end);
        return new QueryRequest(pattern,zone,start,end);
    }
    public static QueryRequest dates(String pattern,String zone,LocalDate start,LocalDate end) {
        if(start==null||end==null)throw new IllegalArgumentException("RANGE_REQUIRED");
        if(end.isBefore(start))throw new IllegalArgumentException("RANGE_REVERSED");
        return new QueryRequest(pattern,zone,start,end);
    }
}
