package io.github.valuetodays.datetime.jdbc;

import com.mysql.cj.MysqlType;
import com.mysql.cj.jdbc.ConnectionImpl;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.*;
import java.time.*;
import java.time.zone.ZoneRulesProvider;
import java.util.*;

/**
 * Raw JDBC probe. The case file contains inputs and API choices only, never
 * expectations. Each execution emits base64-encoded UTF-8 fields on stdout.
 * No test verdicts, SQL fallback, or time-zone corrections in this probe.
 */
public final class Probe {
    static final Set<String> COLUMNS = Set.of("dt0","dt3","dt6","ts0","ts3","ts6","date","time0","time3","time6","bigint");
    static final String STATE = "SELECT CONNECTION_ID(), @@global.time_zone, @@session.time_zone, @@system_time_zone, @@session.sql_mode, @@autocommit";

    private Probe() {}
    static String encode(String s) {
        return Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8));
    }
    // The raw Connector/J property is nullable; do not substitute LOCAL in evidence.
    static String rawConnectionZone(String value) { return value == null ? "<UNSET>" : value; }
    static void emit(String kind, String... fields) {
        StringJoiner line = new StringJoiner("\t", "EXP08\t" + kind + "\t", "");
        for (int i=0;i<fields.length;i++)
            line.add(encode(Objects.requireNonNull(fields[i],kind+" field["+i+"] unexpectedly null")));
        System.out.println(line);
    }
    static Class<?> type(String t) {
        return switch (t) {
            case "utilDate" -> java.util.Date.class;
            case "sqlDate" -> java.sql.Date.class;
            case "sqlTime" -> Time.class;
            case "timestamp" -> Timestamp.class;
            case "instant" -> Instant.class;
            case "ldt" -> LocalDateTime.class;
            case "odt" -> OffsetDateTime.class;
            case "zdt" -> ZonedDateTime.class;
            case "date" -> LocalDate.class;
            case "time" -> LocalTime.class;
            case "long" -> Long.class;
            case "duration" -> Duration.class;
            case "string" -> String.class;
            default -> throw new IllegalArgumentException("Unknown type: " + t);
        };
    }
    static Object value(String t, String s) {
        return switch (t) {
            case "utilDate" -> java.util.Date.from(Instant.parse(s));
            case "timestamp" -> Timestamp.from(Instant.parse(s));
            case "instant" -> Instant.parse(s);
            case "sqlDate" -> java.sql.Date.valueOf(s);
            case "sqlDateEpoch" -> new java.sql.Date(Instant.parse(s).toEpochMilli());
            case "sqlTime" -> Time.valueOf(s);
            case "sqlTimeEpoch" -> new Time(Instant.parse(s).toEpochMilli());
            case "ldt" -> LocalDateTime.parse(s);
            case "odt" -> OffsetDateTime.parse(s);
            case "zdt" -> ZonedDateTime.parse(s);
            case "date" -> LocalDate.parse(s);
            case "time" -> LocalTime.parse(s);
            case "long" -> Long.valueOf(s);
            case "duration" -> Duration.parse(s);
            case "string" -> s;
            case "null" -> null;
            default -> throw new IllegalArgumentException("Unknown input type: " + t);
        };
    }
    static String instant(Instant x) {
        return x.getEpochSecond() + ":" + String.format(Locale.ROOT,"%09d", x.getNano());
    }
    static String clock(LocalTime x) {
        return String.format(Locale.ROOT,"%02d:%02d:%02d.%09d",x.getHour(),x.getMinute(),x.getSecond(),x.getNano());
    }
    static String local(LocalDateTime x) { return x.toLocalDate() + "T" + clock(x.toLocalTime()); }
    static String normalize(Object x) {
        if (x == null) return "<NULL>";
        if (x instanceof Timestamp t) return instant(t.toInstant());
        if (x instanceof java.sql.Date d) return d.toLocalDate().toString();
        if (x instanceof Time t) return clock(t.toLocalTime());
        if (x instanceof java.util.Date d) return instant(d.toInstant());
        if (x instanceof Instant i) return instant(i);
        if (x instanceof LocalDateTime l) return local(l);
        if (x instanceof LocalTime l) return clock(l);
        if (x instanceof OffsetDateTime o) return instant(o.toInstant()) + "|" + o.getOffset();
        if (x instanceof ZonedDateTime z) return instant(z.toInstant()) + "|" + z.getOffset() + "|" + z.getZone().getId();
        if (x instanceof Duration d) return d.getSeconds() + ":" + String.format(Locale.ROOT,"%09d",d.getNano());
        return x.toString();
    }
    static String raw(Object x) {
        if (x instanceof java.util.Date d)
            return x + "|millis=" + d.getTime() + (x instanceof Timestamp t ? "|nanos=" + t.getNanos() : "");
        return String.valueOf(x);
    }
    static String cls(Object x) { return x == null ? "<NULL>" : x.getClass().getName(); }
    static Calendar cal(String api) {
        int i = api.indexOf('@');
        if (i < 0) return null;
        return Calendar.getInstance(TimeZone.getTimeZone(ZoneId.of(api.substring(i + 1))), Locale.ROOT);
    }
    static String method(String api) { return api.split("@",2)[0]; }
    static int sqlType(String column) {
        if (column.startsWith("dt") || column.startsWith("ts")) return Types.TIMESTAMP;
        if (column.equals("date")) return Types.DATE;
        if (column.startsWith("time")) return Types.TIME;
        if (column.equals("bigint")) return Types.BIGINT;
        throw new IllegalArgumentException(column);
    }
    static void bind(PreparedStatement p, String api, String column, Object x, Calendar c) throws SQLException {
        switch (method(api)) {
            case "object" -> p.setObject(2,x);
            case "objectIntTimestamp" -> p.setObject(2,x,Types.TIMESTAMP);
            case "objectSqlTimestamp" -> p.setObject(2,x,JDBCType.TIMESTAMP);
            case "objectMysqlDatetime" -> p.setObject(2,x,MysqlType.DATETIME);
            case "timestamp" -> { if (c == null) p.setTimestamp(2,(Timestamp)x); else p.setTimestamp(2,(Timestamp)x,c); }
            case "date" -> { if (c == null) p.setDate(2,(java.sql.Date)x); else p.setDate(2,(java.sql.Date)x,c); }
            case "time" -> { if (c == null) p.setTime(2,(Time)x); else p.setTime(2,(Time)x,c); }
            case "string" -> p.setString(2,(String)x);
            case "long" -> p.setLong(2,(Long)x);
            case "null" -> p.setNull(2,sqlType(column));
            default -> throw new IllegalArgumentException(api);
        }
    }
    static Object read(ResultSet r, String api, String target, Calendar c) throws SQLException {
        return switch (method(api)) {
            case "typed" -> r.getObject(1,type(target));
            case "object" -> r.getObject(1);
            case "timestamp" -> c == null ? r.getTimestamp(1) : r.getTimestamp(1,c);
            case "instantViaTimestamp" -> {
                Timestamp t = c == null ? r.getTimestamp(1) : r.getTimestamp(1,c);
                yield t == null ? null : t.toInstant();
            }
            case "date" -> c == null ? r.getDate(1) : r.getDate(1,c);
            case "time" -> c == null ? r.getTime(1) : r.getTime(1,c);
            case "string" -> r.getString(1);
            case "long" -> r.getLong(1);
            default -> throw new IllegalArgumentException(api);
        };
    }
    static String warning(SQLWarning w) {
        StringJoiner j = new StringJoiner("\n");
        for (int n=0; w!=null; w=w.getNextWarning()) {
            if (++n>100) throw new IllegalStateException("warning chain loop");
            j.add(w.getClass().getName()+"|"+w.getSQLState()+"|"+w.getErrorCode()+"|"+w.getMessage());
        }
        return j.toString();
    }
    // Include both JDBC next-exception links and Java cause links, with
    // identity-based deduplication (some drivers link the same exception twice).
    static String diagnostics(Throwable root) {
        StringJoiner j=new StringJoiner("\n");
        Deque<Throwable> pending=new ArrayDeque<>();
        Set<Throwable> seen=Collections.newSetFromMap(new IdentityHashMap<>());
        pending.add(root);
        while(!pending.isEmpty()){
            Throwable e=pending.removeFirst();
            if(!seen.add(e))continue;
            if(seen.size()>100)throw new IllegalStateException("exception graph too large");
            if(e instanceof SQLException se){
                j.add(se.getClass().getName()+"|"+se.getSQLState()+"|"+se.getErrorCode()+"|"+se.getMessage());
                if(se.getNextException()!=null)pending.addLast(se.getNextException());
            }else{
                j.add(e.getClass().getName()+"|<NO_SQLSTATE>|<NO_VENDOR_CODE>|"+e.getMessage());
            }
            if(e.getCause()!=null)pending.addLast(e.getCause());
        }
        return j.toString();
    }
    static String[] state(Connection c) throws SQLException {
        try (Statement s=c.createStatement(); ResultSet r=s.executeQuery(STATE)) {
            if(!r.next()) throw new SQLException("state row missing");
            String[] a=new String[6];
            for(int i=0;i<a.length;i++) a[i]=r.getString(i+1);
            if(r.next()) throw new SQLException("multiple state rows");
            return a;
        }
    }
    static long counter(Connection c, String name) throws SQLException {
        if(!Set.of("Com_stmt_prepare","Com_stmt_execute").contains(name)) throw new IllegalArgumentException(name);
        try(Statement s=c.createStatement();ResultSet r=s.executeQuery("SHOW SESSION STATUS LIKE '"+name+"'")) {
            if(!r.next()) throw new SQLException("counter missing "+name);
            return r.getLong(2);
        }
    }
    static void runCase(Connection c, String[] a) throws SQLException {
        if(a.length!=7) throw new IllegalArgumentException("case field count "+a.length);
        String key=a[0], direction=a[1], column=a[2], row=a[3], t=a[4], api=a[5], input=a[6];
        if(!COLUMNS.contains(column) || !row.matches("[A-Za-z0-9_.-]{1,120}"))
            throw new IllegalArgumentException("invalid identifier");
        boolean write=direction.equals("W");
        if(!write && !direction.equals("R")) throw new IllegalArgumentException(direction);
        String table="exp08_"+column;
        String sql=write ? "INSERT INTO "+table+" (id,v) VALUES (?,?)" : "SELECT v FROM "+table+" WHERE id=?";
        Calendar calendar=cal(api);
        Object x=write ? value(t,input) : null;
        String in=write ? normalize(x) : "";
        String before=calendar==null?"":calendar.getTimeZone().getID();
        String stage="prepare", statement="", outClass="", out="", rawValue="", warnings="", error="", nullFlag="";
        String status="OK";
        try(PreparedStatement p=c.prepareStatement(sql)) {
            statement=p.getClass().getName();
            stage="bind"; p.setString(1,row);
            if(write) bind(p,api,column,x,calendar);
            stage="execute";
            if(write) {
                int n=p.executeUpdate();
                if(n!=1) throw new IllegalStateException("unexpected update count "+n);
                warnings=warning(p.getWarnings());
            } else {
                try(ResultSet r=p.executeQuery()) {
                    stage="row";
                    if(!r.next()) throw new IllegalStateException("missing row "+row);
                    stage="read";
                    Object y=read(r,api,t,calendar);
                    nullFlag=Boolean.toString(r.wasNull());
                    outClass=cls(y); out=normalize(y); rawValue=raw(y);
                    warnings=warning(r.getWarnings())+warning(p.getWarnings());
                    if(r.next()) throw new IllegalStateException("extra row "+row);
                }
            }
        } catch(SQLException e) {
            status="SQL_ERROR"; error=diagnostics(e);
        }
        String after=calendar==null?"":calendar.getTimeZone().getID();
        emit("CASE",key,direction,column,row,t,api,input,in,status,stage,statement,
                outClass,out,rawValue,nullFlag,warnings,error,before,after,write?raw(x):"");
    }
    public static void main(String[] args) throws Exception {
        if(args.length!=3) throw new IllegalArgumentException("usage: Probe CASES PROPERTIES RUN_ID");
        Path cases=Path.of(args[0]);
        Properties p=new Properties();
        try(var in=Files.newBufferedReader(Path.of(args[1]),StandardCharsets.UTF_8)){p.load(in);}
        String url=p.getProperty("url");
        if(!"jdbc:mysql://127.0.0.1:19001/datetime_lab".equals(url))
            throw new IllegalArgumentException("Only the isolated m01 lab is supported by this probe");
        p.remove("url");
        String mode=p.getProperty("lab.sqlMode","");
        p.remove("lab.sqlMode");
        p.setProperty("user","lab_jdbc");
        p.setProperty("password",Objects.requireNonNull(System.getenv("EXP08_JDBC_PASSWORD"),"missing lab credential"));
        p.setProperty("autoReconnect","false"); p.setProperty("rewriteBatchedStatements","false");
        p.setProperty("connectTimeout","10000"); p.setProperty("socketTimeout","30000");
        p.setProperty("allowPublicKeyRetrieval","true"); p.setProperty("sslMode","DISABLED");
        if(!mode.isEmpty()){
            if(!mode.matches("[A-Z0-9_,]+")) throw new IllegalArgumentException("sql mode");
            // initializePropsFromServer applies sessionVariables before loading sql_mode.
            p.setProperty("sessionVariables","sql_mode='"+mode+"'");
        }
        try(Connection c=DriverManager.getConnection(url,p)) {
            String[] st=state(c);
            ConnectionImpl ci=c.unwrap(ConnectionImpl.class);
            var props=ci.getPropertySet();
            String tz=ci.getSession().getServerSession().getSessionTimeZone().getID();
            DatabaseMetaData md=c.getMetaData();
            String account,uuid;
            try(Statement s=c.createStatement(); ResultSet r=s.executeQuery("SELECT CURRENT_USER(), @@server_uuid")){
                if(!r.next())throw new SQLException("missing account/server identity");
                account=r.getString(1);uuid=r.getString(2);
                if(r.next())throw new SQLException("duplicate account/server identity");
            }
            Instant t1=Instant.parse("2026-12-31T17:30:00Z"),t2=Instant.parse("2026-07-01T17:30:00Z");
            TimeZone ct=ci.getSession().getServerSession().getSessionTimeZone();
            emit("ENV",args[2],ZoneId.systemDefault().getId(),System.getProperty("java.version"),
                    System.getProperty("java.runtime.version"),System.getProperty("java.vendor"),
                    ZoneRulesProvider.getVersions("America/New_York").lastKey(),md.getDriverVersion(),
                    md.getDatabaseProductVersion(),tz,
                    rawConnectionZone(props.getStringProperty(com.mysql.cj.conf.PropertyKey.connectionTimeZone).getValue()),
                    String.valueOf(props.getBooleanProperty(com.mysql.cj.conf.PropertyKey.forceConnectionTimeZoneToSession).getValue()),
                    String.valueOf(props.getBooleanProperty(com.mysql.cj.conf.PropertyKey.preserveInstants).getValue()),
                    String.valueOf(props.getBooleanProperty(com.mysql.cj.conf.PropertyKey.useServerPrepStmts).getValue()),
                    st[0],st[1],st[2],st[3],st[4],st[5],
                    ci.getSession().getServerSession().getServerVariable("sql_mode"),
                    String.valueOf(props.getBooleanProperty(com.mysql.cj.conf.PropertyKey.sendFractionalSeconds).getValue()),
                    "sendFractionalSeconds="+props.getBooleanProperty(com.mysql.cj.conf.PropertyKey.sendFractionalSeconds).getValue()
                    +";sendFractionalSecondsForTime="+props.getBooleanProperty(com.mysql.cj.conf.PropertyKey.sendFractionalSecondsForTime).getValue()
                    +";treatMysqlDatetimeAsTimestamp="+props.getBooleanProperty(com.mysql.cj.conf.PropertyKey.treatMysqlDatetimeAsTimestamp).getValue()
                    +";treatUtilDateAsTimestamp="+props.getBooleanProperty(com.mysql.cj.conf.PropertyKey.treatUtilDateAsTimestamp).getValue()
                    +";noDatetimeStringSync="+props.getBooleanProperty(com.mysql.cj.conf.PropertyKey.noDatetimeStringSync).getValue()
                    +";zeroDateTimeBehavior="+props.getEnumProperty(com.mysql.cj.conf.PropertyKey.zeroDateTimeBehavior).getValue(),
                    account,uuid,
                    String.valueOf(ZoneId.systemDefault().getRules().getOffset(t1).getTotalSeconds()),
                    String.valueOf(ZoneId.systemDefault().getRules().getOffset(t2).getTotalSeconds()),
                    String.valueOf(ct.getOffset(t1.toEpochMilli())/1000),
                    String.valueOf(ct.getOffset(t2.toEpochMilli())/1000));
            long prep=counter(c,"Com_stmt_prepare"), exec=counter(c,"Com_stmt_execute");
            int n=0;
            for(String line:Files.readAllLines(cases,StandardCharsets.UTF_8)) {
                if(line.isEmpty()) throw new IllegalArgumentException("empty case line");
                runCase(c,line.split("\t",-1)); n++;
            }
            String[] end=state(c);
            emit("END",args[2],Integer.toString(n),Long.toString(counter(c,"Com_stmt_prepare")-prep),
                    Long.toString(counter(c,"Com_stmt_execute")-exec),
                    end[0],end[1],end[2],end[3],end[4],end[5],
                    ci.getSession().getServerSession().getSessionTimeZone().getID());
        }
    }
}
