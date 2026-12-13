package io.github.valuetodays.datetime.persistence;

import com.zaxxer.hikari.*;
import java.sql.*;
import java.time.Instant;
import java.util.Properties;

/** First deterministic pool lifecycle slice. No implicit retry or fabricated connection id. */
public final class PoolMain {
    private static String scalar(Connection c,String sql)throws SQLException{
        try(Statement s=c.createStatement();ResultSet r=s.executeQuery(sql)){
            if(!r.next())throw new SQLException("missing scalar");String x=r.getString(1);
            if(r.next())throw new SQLException("extra scalar");return x;
        }
    }
    private static void state(String step,Connection c)throws SQLException{
        String[] a=Evidence.state(c);String[] b=new String[a.length+2];b[0]=step;System.arraycopy(a,0,b,1,a.length);b[b.length-1]=scalar(c,"SELECT @exp09_init");
        Evidence.emit("POOL",b);
    }
    private static void sql(Connection c,String q)throws SQLException{try(Statement s=c.createStatement()){s.execute(q);}}
    private static void writeRead(Connection c,String id)throws SQLException{
        Instant t=Instant.parse("2026-12-31T17:30:00Z");
        try(PreparedStatement p=c.prepareStatement("INSERT INTO exp09_core(id,v_instant) VALUES (?,?)")){
            p.setString(1,id);p.setTimestamp(2,Timestamp.from(t));if(p.executeUpdate()!=1)throw new SQLException("insert count");
        }
        try(PreparedStatement p=c.prepareStatement("SELECT v_instant FROM exp09_core WHERE id=?")){
            p.setString(1,id);try(ResultSet r=p.executeQuery()){if(!r.next())throw new SQLException("missing");Evidence.emit("POOL_READ",id,r.getTimestamp(1).toInstant().toString());if(r.next())throw new SQLException("extra");}
        }
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=1||!args[0].matches("[A-Za-z0-9_-]+"))throw new IllegalArgumentException("usage: ID");
        HikariConfig cfg=new HikariConfig();cfg.setJdbcUrl(Evidence.URL);cfg.setDataSourceProperties(Evidence.props("K3"));
        cfg.setMaximumPoolSize(1);cfg.setMinimumIdle(1);cfg.setMaxLifetime(0);cfg.setIdleTimeout(0);cfg.setConnectionTimeout(10000);
        cfg.setConnectionInitSql("SET @exp09_init='initial'");
        try(HikariDataSource pool=new HikariDataSource(cfg)){
            try(Connection c=pool.getConnection()){state("initial",c);sql(c,"SET SESSION time_zone='-05:00', @exp09_init='changed'");state("mutated",c);}
            try(Connection c=pool.getConnection()){state("reborrow",c);writeRead(c,args[0]+"-polluted");}
            pool.getHikariPoolMXBean().softEvictConnections();
            try(Connection c=pool.getConnection()){state("evicted",c);writeRead(c,args[0]+"-new");}
        }
        Evidence.emit("POOL_END",args[0]);
    }
}
