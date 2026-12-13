package io.github.valuetodays.datetime.order;
import java.time.*;
import io.github.valuetodays.datetime.lab.business.*;
import io.github.valuetodays.datetime.persistence.Handlers;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class OrderContractTest {
    static final Instant T=Instant.parse("2026-12-31T17:30:00Z");
    static final ZoneId B=ZoneId.of("Asia/Shanghai");
    static OrderTimeService service(){return OrderMain.service(T,B);}
    @Test void sourceOnce(){var c=new OrderMain.CountingClock(T);var o=new OrderTimeService(c,B,Duration.ofMinutes(30)).create("O");assertEquals(1,c.reads.get());assertEquals(T.plusSeconds(1800),o.expiredAt());}
    @Test void strictPrecision(){assertDoesNotThrow(()->OrderMain.precision(T.plusNanos(1000)));assertThrows(IllegalArgumentException.class,()->OrderMain.precision(T.plusNanos(1)));}
    @Test void boundary(){var s=service();var o=s.create("O");assertArrayEquals(new String[]{"false","true","true"},OrderMain.expiry(o));assertThrows(IllegalArgumentException.class,()->s.markPaid(o,o.expiredAt()));assertArrayEquals(new String[]{"false","false","false"},OrderMain.expiry(s.markPaid(o,o.expiredAt().minusNanos(1000))));}
    @Test void settlement(){var s=service();var o=s.markPaid(s.create("O"),T.plusSeconds(900));assertEquals(LocalDate.parse("2027-01-01"),OrderMain.expectedDate(o));assertThrows(IllegalStateException.class,()->OrderMain.verified(new OrderRow(o,LocalDate.parse("2026-12-31"))));}
    @Test void integer(){assertEquals(-1,Handlers.encode(Instant.ofEpochSecond(-1,999999999),1000000));assertEquals(Instant.ofEpochSecond(-1,999999000),Handlers.decode(-1,1000000));}
}
