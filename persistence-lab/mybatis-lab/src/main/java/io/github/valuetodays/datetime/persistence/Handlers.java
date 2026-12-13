package io.github.valuetodays.datetime.persistence;

import org.apache.ibatis.type.*;
import java.sql.*;
import java.time.*;
import java.math.BigInteger;
import java.util.Calendar;
import java.util.TimeZone;

/** Each handler has exactly one storage contract; registration is explicit per mapping. */
public final class Handlers {
    private Handlers() {}
    public abstract static class InstantBase extends BaseTypeHandler<Instant> {
        abstract Instant read(ResultSet r,String c) throws SQLException;
        abstract Instant read(ResultSet r,int c) throws SQLException;
        @Override public Instant getNullableResult(ResultSet r,String c) throws SQLException {return read(r,c);}
        @Override public Instant getNullableResult(ResultSet r,int c) throws SQLException {return read(r,c);}
    }
    private static Instant instant(Timestamp x){return x==null?null:x.toInstant();}
    private static Instant utc(LocalDateTime x){return x==null?null:x.toInstant(ZoneOffset.UTC);}
    private static Calendar cal(){return Calendar.getInstance(TimeZone.getTimeZone("UTC"));}
    public static final class TimestampInstant extends InstantBase {
        @Override public void setNonNullParameter(PreparedStatement p,int i,Instant x,JdbcType t)throws SQLException{p.setTimestamp(i,Timestamp.from(x));}
        @Override Instant read(ResultSet r,String c)throws SQLException{return instant(r.getTimestamp(c));}
        @Override Instant read(ResultSet r,int c)throws SQLException{return instant(r.getTimestamp(c));}
        @Override public Instant getNullableResult(CallableStatement r,int c)throws SQLException{return instant(r.getTimestamp(c));}
    }
    public static final class CalendarInstant extends InstantBase {
        @Override public void setNonNullParameter(PreparedStatement p,int i,Instant x,JdbcType t)throws SQLException{p.setTimestamp(i,Timestamp.from(x),cal());}
        @Override Instant read(ResultSet r,String c)throws SQLException{return instant(r.getTimestamp(c,cal()));}
        @Override Instant read(ResultSet r,int c)throws SQLException{return instant(r.getTimestamp(c,cal()));}
        @Override public Instant getNullableResult(CallableStatement r,int c)throws SQLException{return instant(r.getTimestamp(c,cal()));}
    }
    public static final class UtcDatetime extends InstantBase {
        @Override public void setNonNullParameter(PreparedStatement p,int i,Instant x,JdbcType t)throws SQLException{p.setObject(i,LocalDateTime.ofInstant(x,ZoneOffset.UTC));}
        @Override Instant read(ResultSet r,String c)throws SQLException{return utc(r.getObject(c,LocalDateTime.class));}
        @Override Instant read(ResultSet r,int c)throws SQLException{return utc(r.getObject(c,LocalDateTime.class));}
        @Override public Instant getNullableResult(CallableStatement r,int c)throws SQLException{return utc(r.getObject(c,LocalDateTime.class));}
    }
    public static long encode(Instant x,long units) {
        return BigInteger.valueOf(x.getEpochSecond()).multiply(BigInteger.valueOf(units))
            .add(BigInteger.valueOf(x.getNano()/(1_000_000_000L/units))).longValueExact();
    }
    public static Instant decode(long value,long units) {
        return Instant.ofEpochSecond(Math.floorDiv(value,units),Math.floorMod(value,units)*(1_000_000_000L/units));
    }
    public abstract static class Epoch extends InstantBase {
        abstract long units();
        @Override public void setNonNullParameter(PreparedStatement p,int i,Instant x,JdbcType t)throws SQLException{
            try{p.setLong(i,encode(x,units()));}catch(ArithmeticException e){throw new SQLException("epoch unit overflow","22003",e);}
        }
        @Override Instant read(ResultSet r,String c)throws SQLException{long x=r.getLong(c);return r.wasNull()?null:decode(x,units());}
        @Override Instant read(ResultSet r,int c)throws SQLException{long x=r.getLong(c);return r.wasNull()?null:decode(x,units());}
        @Override public Instant getNullableResult(CallableStatement r,int c)throws SQLException{long x=r.getLong(c);return r.wasNull()?null:decode(x,units());}
    }
    public static final class EpochMillis extends Epoch { @Override long units(){return 1000;} }
    public static final class EpochMicros extends Epoch { @Override long units(){return 1000000;} }
    public static final class BusinessLocal extends BaseTypeHandler<LocalDateTime> {
        @Override public void setNonNullParameter(PreparedStatement p,int i,LocalDateTime x,JdbcType t)throws SQLException{p.setObject(i,x);}
        @Override public LocalDateTime getNullableResult(ResultSet r,String c)throws SQLException{return r.getObject(c,LocalDateTime.class);}
        @Override public LocalDateTime getNullableResult(ResultSet r,int c)throws SQLException{return r.getObject(c,LocalDateTime.class);}
        @Override public LocalDateTime getNullableResult(CallableStatement r,int c)throws SQLException{return r.getObject(c,LocalDateTime.class);}
    }
}
