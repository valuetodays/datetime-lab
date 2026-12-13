package io.github.valuetodays.datetime.persistence;

import com.zaxxer.hikari.*;
import java.sql.*;
import java.time.*;
import java.util.*;

/** G07 eight initialization strategies, plus disabled preservation. */
public final class PoolConfigMain {
    private static final Instant T=Instant.parse("2026-12-31T17:30:00Z"), SUMMER=Instant.parse("2026-07-01T17:30:00Z");
    private PoolConfigMain(){}
    static HikariConfig config(String p){
        Properties prop=Evidence.props("K3");
        String init="SET @exp09_init='initial'";
        switch(p){
            case "P01" -> {prop.remove("connectionTimeZone");prop.remove("forceConnectionTimeZoneToSession");}
            case "P02" -> {}
            case "P03" -> {prop.setProperty("forceConnectionTimeZoneToSession","false");init="SET SESSION time_zone='+00:00', @exp09_init='initial'";}
            case "P04" -> prop.setProperty("forceConnectionTimeZoneToSession","false");
            case "P05" -> {prop.setProperty("connectionTimeZone","SERVER");prop.setProperty("forceConnectionTimeZoneToSession","false");}
            case "P06" -> prop.setProperty("connectionTimeZone","LOCAL");
            case "P07" -> init="SET SESSION time_zone='-05:00', @exp09_init='initial'";
            case "P08" -> {prop.setProperty("connectionTimeZone","SERVER");prop.setProperty("forceConnectionTimeZoneToSession","false");init="SET SESSION time_zone='+00:00', @exp09_init='initial'";}
            case "P02_FALSE" -> prop.setProperty("preserveInstants","false");
            case "BAD" -> init="SET SESSION time_zone='Lab/Invalid_Zone'";
            default -> throw new IllegalArgumentException(p);
        }
        HikariConfig c=new HikariConfig();c.setJdbcUrl(Evidence.URL);c.setDataSourceProperties(prop);
        c.setMaximumPoolSize(1);c.setMinimumIdle(1);c.setConnectionTimeout(5000);
        c.setInitializationFailTimeout(1);c.setIdleTimeout(0);c.setMaxLifetime(0);
        // A marker alone is a separate instrumentation SQL; it does not change the session zone.
        c.setConnectionInitSql(init);return c;
    }
    static String one(Connection c,String q)throws SQLException{
        try(Statement s=c.createStatement();ResultSet r=s.executeQuery(q)){
            if(!r.next())throw new SQLException("missing scalar");String x=r.getString(1);
            if(r.next())throw new SQLException("extra scalar");return x==null?"<NULL>":x;
        }
    }
    static void exec(Connection c,String q)throws SQLException{try(Statement s=c.createStatement()){s.execute(q);}}
    static void state(String id,String step,Connection c)throws SQLException{
        String[] a=Evidence.state(c);String[] b=new String[a.length+3];
        b[0]=id;b[1]=step;System.arraycopy(a,0,b,2,a.length);b[b.length-1]=one(c,"SELECT @exp09_init");
        Evidence.emit("CONFIG_STATE",b);
    }
    static void roundtrip(Connection c,String id,Instant t)throws SQLException{
        try(PreparedStatement ps=c.prepareStatement("INSERT INTO exp09_config(id,v) VALUES(?,?)")){
            ps.setString(1,id);ps.setTimestamp(2,Timestamp.from(t));
            var raw=ps.unwrap(com.mysql.cj.jdbc.ClientPreparedStatement.class);
            String type=raw.getQueryBindings().getBindValues()[1].getMysqlType().name();
            if(ps.executeUpdate()!=1)throw new SQLException("wrong insert count");
            Evidence.emit("CONFIG_BIND",id,raw.getClass().getName(),type,Evidence.norm(t));
        }
        try(PreparedStatement ps=c.prepareStatement("SELECT v FROM exp09_config WHERE id=?")){
            ps.setString(1,id);
            try(ResultSet r=ps.executeQuery()){
                if(!r.next())throw new SQLException("missing row");
                Evidence.emit("CONFIG_READ",id,Evidence.norm(r.getTimestamp(1)));
                if(r.next())throw new SQLException("extra row");
            }
        }
    }
    private static void runConfig(String prefix,String p,boolean marker)throws Exception{
        String id=prefix+"-"+p+(marker?"":"-plain");
        HikariConfig cfg=config(p);if(!marker){
            // No marker counterpart: preserve only actual initialization SQL.
            String init=cfg.getConnectionInitSql();
            cfg.setConnectionInitSql(init.startsWith("SET @")?null:init.replace(", @exp09_init='initial'",""));
        }
        try(HikariDataSource ds=new HikariDataSource(cfg)){
            try(Connection c=ds.getConnection()){
                state(id,"first",c);
                roundtrip(c,id+"-T1",T);roundtrip(c,id+"-T2",SUMMER);
                if(marker)exec(c,"SET @exp09_init='changed'");
            }
            try(Connection c=ds.getConnection()){state(id,"borrow",c);}
        }
    }
    private static void isolation(String prefix)throws Exception{
        String id=prefix+"-isolation";
        try(HikariDataSource a=new HikariDataSource(config("P02"));HikariDataSource b=new HikariDataSource(config("P07"));
            Connection x=a.getConnection();Connection y=b.getConnection()){
            state(id,"a-initial",x);state(id,"b-initial",y);
            exec(x,"SET SESSION time_zone='+08:00'");state(id,"a-polluted",x);state(id,"b-unchanged",y);
            // check-only: no write while S does not match fixed UTC contract.
            if(!Set.of("+00:00","UTC","Z").contains(one(x,"SELECT @@session.time_zone")))Evidence.emit("CHECK_REJECT",id,"a-polluted");
            else throw new IllegalStateException("pollution not detected");
            exec(x,"SET SESSION time_zone='+00:00'");state(id,"a-restored",x);
            roundtrip(x,id+"-restored",T);roundtrip(y,id+"-b",T);
        }
        try(HikariDataSource bad=new HikariDataSource(config("BAD"));Connection c=bad.getConnection()){
            throw new IllegalStateException("invalid init admitted to pool");
        }catch(RuntimeException|SQLException e){
            if(e instanceof IllegalStateException)throw e;
            Evidence.emit("INIT_REJECT",id,Evidence.diagnostics(e));
        }
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=1||!args[0].matches("[a-z0-9-]+"))throw new IllegalArgumentException("prefix");
        String prefix=args[0];
        Evidence.emit("CONFIG_ENV",ZoneId.systemDefault().getId(),System.getProperty("java.runtime.version"),System.getProperty("java.vendor"),
            java.time.zone.ZoneRulesProvider.getVersions("America/New_York").lastKey());
        for(String p:new String[]{"P01","P02","P03","P04","P05","P06","P07","P08","P02_FALSE"}){
            runConfig(prefix,p,true);runConfig(prefix,p,false);
        }
        isolation(prefix);
        Evidence.emit("CONFIG_END",prefix);
    }
}
