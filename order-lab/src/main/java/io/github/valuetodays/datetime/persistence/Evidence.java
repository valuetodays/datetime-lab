package io.github.valuetodays.datetime.persistence;

import java.nio.charset.StandardCharsets;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.sql.*;
import com.mysql.cj.jdbc.ConnectionImpl;
import com.mysql.cj.conf.PropertyKey;

public final class Evidence {
    private Evidence(){}
    public static void emit(String kind,String...fields){
        StringJoiner j=new StringJoiner("\t");j.add("EXP10").add(kind);
        for(String s:fields)j.add(Base64.getEncoder().encodeToString(Objects.requireNonNull(s).getBytes(StandardCharsets.UTF_8)));
        System.out.println(j);
    }
    public static String cls(Object v){return v==null?"<NULL>":v.getClass().getName();}
    public static String norm(Object v){
        if(v==null)return "<NULL>";
        if(v instanceof Timestamp x)return x.toInstant().toString();
        if(v instanceof java.sql.Date x)return x.toLocalDate().toString();
        if(v instanceof java.sql.Time x)return x.toLocalTime().toString();
        if(v instanceof java.util.Date x)return x.toInstant().toString();
        if(v instanceof OffsetDateTime x)return x.toInstant().toString();
        if(v instanceof ZonedDateTime x)return x.toInstant().toString();
        if(v instanceof LocalDateTime x)return x.format(DateTimeFormatter.ofPattern("uuuu-MM-dd'T'HH:mm:ss.SSSSSSSSS"));
        if(v instanceof LocalTime x)return x.format(DateTimeFormatter.ofPattern("HH:mm:ss.SSSSSSSSS"));
        return v.toString();
    }
    public static String raw(Object v){return v==null?"<NULL>":v.toString();}
    public static String[] state(Connection c)throws SQLException{
        var ci=c.unwrap(ConnectionImpl.class);var p=ci.getPropertySet();
        try(Statement st=c.createStatement();ResultSet r=st.executeQuery("SELECT CONNECTION_ID(),@@server_uuid,@@global.time_zone,@@session.time_zone,@@system_time_zone,@@session.sql_mode,CURRENT_USER()")){
            if(!r.next())throw new SQLException("missing state");
            String[] a=new String[16];for(int i=0;i<7;i++)a[i]=r.getString(i+1);
            if(r.next())throw new SQLException("extra state row");
            a[7]=ci.getSession().getServerSession().getSessionTimeZone().getID();
            a[8]=String.valueOf(p.getStringProperty(PropertyKey.connectionTimeZone).getValue());
            a[9]=String.valueOf(p.getBooleanProperty(PropertyKey.forceConnectionTimeZoneToSession).getValue());
            a[10]=String.valueOf(p.getBooleanProperty(PropertyKey.preserveInstants).getValue());
            a[11]=c.getMetaData().getDriverVersion();a[12]=c.getMetaData().getDatabaseProductVersion();
            a[13]=String.valueOf(p.getBooleanProperty(PropertyKey.useServerPrepStmts).getValue());
            a[14]=String.valueOf(p.getBooleanProperty(PropertyKey.sendFractionalSeconds).getValue());
            a[15]=String.valueOf(c.getAutoCommit());
            return a;
        }
    }
    public static Properties props(String k){
        Properties p=new Properties();
        p.setProperty("user","lab_exp10");
        p.setProperty("password",Objects.requireNonNull(System.getenv("EXP10_PASSWORD")));
        p.setProperty("sslMode","DISABLED");p.setProperty("allowPublicKeyRetrieval","true");
        p.setProperty("autoReconnect","false");p.setProperty("connectTimeout","10000");p.setProperty("socketTimeout","30000");
        p.setProperty("useServerPrepStmts","false");p.setProperty("preserveInstants","true");
        p.setProperty("sendFractionalSeconds","true");
        switch(k){
            case "BAD" -> {p.setProperty("connectionTimeZone","LOCAL");p.setProperty("forceConnectionTimeZoneToSession","false");}
            case "K1" -> {p.setProperty("connectionTimeZone","SERVER");p.setProperty("forceConnectionTimeZoneToSession","false");}
            case "K2" -> {p.setProperty("connectionTimeZone","LOCAL");p.setProperty("forceConnectionTimeZoneToSession","true");}
            case "K3" -> {p.setProperty("connectionTimeZone","UTC");p.setProperty("forceConnectionTimeZoneToSession","true");}
            default -> throw new IllegalArgumentException("unknown contract "+k);
        }
        return p;
    }
    public static final String URL="jdbc:mysql://127.0.0.1:19001/datetime_lab";
    public static String diagnostics(Throwable e){
        StringJoiner s=new StringJoiner("|");
        for(Throwable t=e;t!=null;t=t.getCause()){
            s.add(t.getClass().getName()).add(String.valueOf(t.getMessage()));
            if(t instanceof SQLException q)s.add(String.valueOf(q.getSQLState())).add(String.valueOf(q.getErrorCode()));
        }
        return s.toString();
    }
}
