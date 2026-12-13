package io.github.valuetodays.datetime.jdbc;

import com.mysql.cj.conf.PropertyKey;
import com.mysql.cj.jdbc.ConnectionImpl;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.*;
import java.time.*;
import java.time.zone.ZoneRulesProvider;
import java.util.*;

/** Separate connect/Session specialty probe, including expected connect failures.
 *  Only designated loopback lab endpoints are allowed. No expectation is sent.
 */
public final class ConfigProbe {
    private ConfigProbe() {}
    private static final Set<String> URLS = Set.of(
        "jdbc:mysql://127.0.0.1:19001/datetime_lab",
        "jdbc:mysql://127.0.0.1:19005/datetime_lab",
        "jdbc:mysql://127.0.0.1:19009/datetime_lab",
        "jdbc:mysql://127.0.0.1:19013/datetime_lab",
        "jdbc:mysql://127.0.0.1:19014/datetime_lab");
    private static final Instant T1=Instant.parse("2026-12-31T17:30:00Z");
    private static String zone(ConnectionImpl c) {
        return c.getSession().getServerSession().getSessionTimeZone().getID();
    }
    private static String single(Connection c,String sql) throws SQLException {
        try(Statement s=c.createStatement();ResultSet r=s.executeQuery(sql)){
            if(!r.next())throw new SQLException("missing state row");
            String x=r.getString(1);
            if(r.next())throw new SQLException("multiple state rows");
            return x;
        }
    }
    private static void status(String event,String id,Connection c,ConnectionImpl ci) throws SQLException {
        String[] st=Probe.state(c);
        var p=ci.getPropertySet();
        Probe.emit(event,id,st[0],st[1],st[2],st[3],st[4],st[5],zone(ci),
            Probe.rawConnectionZone(p.getStringProperty(PropertyKey.connectionTimeZone).getValue()),
            String.valueOf(p.getBooleanProperty(PropertyKey.forceConnectionTimeZoneToSession).getValue()),
            String.valueOf(p.getBooleanProperty(PropertyKey.preserveInstants).getValue()),
            c.getMetaData().getDriverVersion(),c.getMetaData().getDatabaseProductVersion(),
            single(c,"SELECT CURRENT_USER()"),single(c,"SELECT @@server_uuid"));
    }
    public static void main(String[] args) throws Exception {
        if(args.length!=3)throw new IllegalArgumentException("usage: ConfigProbe PROPERTIES ID ACTION");
        String id=args[1],action=args[2];
        if(!id.matches("[A-Z0-9_]+") || !Set.of("inspect","roundtrip","mutate").contains(action))
            throw new IllegalArgumentException("invalid case");
        Properties p=new Properties();
        try(var in=Files.newBufferedReader(Path.of(args[0]),StandardCharsets.UTF_8)){p.load(in);}
        String url=p.getProperty("url");
        if(!URLS.contains(url))throw new IllegalArgumentException("isolated lab endpoints only");
        p.remove("url");
        p.setProperty("user","lab_jdbc");
        p.setProperty("password",Objects.requireNonNull(System.getenv("EXP08_JDBC_PASSWORD")));
        p.setProperty("autoReconnect","false");
        p.setProperty("sslMode","DISABLED");p.setProperty("allowPublicKeyRetrieval","true");
        p.setProperty("connectTimeout","10000");p.setProperty("socketTimeout","30000");
        Probe.emit("CONFIG_START",id,ZoneId.systemDefault().getId(),System.getProperty("java.version"),
            System.getProperty("java.runtime.version"),System.getProperty("java.vendor"),
            ZoneRulesProvider.getVersions("America/New_York").lastKey());
        String stage="connect";
        try(Connection c=DriverManager.getConnection(url,p)){
            stage="detect";
            ConnectionImpl ci=c.unwrap(ConnectionImpl.class);
            status("CONFIG_ENV",id,c,ci);
            if(action.equals("mutate")){
                stage="set-session";
                try(Statement s=c.createStatement()){s.execute("SET SESSION time_zone='-05:00'");}
                status("CONFIG_MUTATED",id,c,ci);
            }
            if(!action.equals("inspect")){
                stage="write";
                try(PreparedStatement s=c.prepareStatement("INSERT INTO exp08_ts6 (id,v) VALUES (?,?)")){
                    s.setString(1,"config-"+id);s.setTimestamp(2,Timestamp.from(T1));
                    if(s.executeUpdate()!=1)throw new IllegalStateException("unexpected insert count");
                    Probe.emit("CONFIG_WRITE",id,Probe.warning(s.getWarnings()),s.getClass().getName(),Probe.instant(T1));
                }
                stage="read";
                try(PreparedStatement s=c.prepareStatement("SELECT v FROM exp08_ts6 WHERE id=?")){
                    s.setString(1,"config-"+id);
                    try(ResultSet r=s.executeQuery()){
                        if(!r.next())throw new IllegalStateException("missing configuration control row");
                        Timestamp t=r.getTimestamp(1);
                        Probe.emit("CONFIG_READ",id,Probe.normalize(t),Probe.raw(t),Probe.warning(r.getWarnings()));
                        if(r.next())throw new IllegalStateException("extra configuration control row");
                    }
                }
            }
            stage="end";
            status("CONFIG_END",id,c,ci);
        }catch(SQLException | DateTimeException | com.mysql.cj.exceptions.CJException ex){
            Probe.emit("CONFIG_ERROR",id,stage,ex.getClass().getName(),String.valueOf(ex.getMessage()),
                ex instanceof SQLException se ? Probe.diagnostics(se) : "");
        }
    }
}
