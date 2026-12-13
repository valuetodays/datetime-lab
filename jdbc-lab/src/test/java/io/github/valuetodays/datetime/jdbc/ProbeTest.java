package io.github.valuetodays.datetime.jdbc;

import java.sql.Timestamp;
import java.time.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ProbeTest {
    @Test void instantIsNotLocalText() {
        assertEquals("1798738200:123456789", Probe.normalize(Timestamp.from(Instant.parse("2026-12-31T17:30:00.123456789Z"))));
    }
    @Test void localFieldsHaveNoEpoch() {
        assertEquals("2027-01-01T01:30:00.000000000", Probe.normalize(LocalDateTime.of(2027,1,1,1,30)));
    }
    @Test void typedOffsetRetainedInObservation() {
        assertEquals("1798738200:000000000|+08:00", Probe.normalize(OffsetDateTime.parse("2027-01-01T01:30:00+08:00")));
    }
    @Test void signedDurationIsNotLocalTime() {
        assertEquals("-5400:000000000", Probe.normalize(Duration.ofMinutes(-90)));
    }
    @Test void omittedZoneIsNotExplicitLocal() {
        assertEquals("<UNSET>",Probe.rawConnectionZone(null));
        assertEquals("LOCAL",Probe.rawConnectionZone("LOCAL"));
        assertEquals("",Probe.rawConnectionZone(""));
        assertEquals("UTC",Probe.rawConnectionZone("UTC"));
    }
    @Test void wrappedConnectionErrorRetainsBothExceptionLinks() {
        var cause=new java.time.zone.ZoneRulesException("Unknown time-zone ID: Lab/Invalid_Zone");
        var root=new java.sql.SQLNonTransientConnectionException("Could not create connection to database server.","08001",0,cause);
        var next=new java.sql.SQLException("server detail","HY000",1298,cause);
        root.setNextException(next);
        String detail=Probe.diagnostics(root);
        assertTrue(detail.startsWith("java.sql.SQLNonTransientConnectionException|08001|0|"));
        assertTrue(detail.contains("java.sql.SQLException|HY000|1298|server detail"));
        assertTrue(detail.contains("java.time.zone.ZoneRulesException|<NO_SQLSTATE>|<NO_VENDOR_CODE>|Unknown time-zone ID: Lab/Invalid_Zone"));
        assertEquals(3,detail.lines().count());
    }
    @Test void nullAndZeroAreDistinct() {
        assertNotEquals(Probe.normalize(null),Probe.normalize(0L));
    }
}
