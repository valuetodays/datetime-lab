package io.github.valuetodays.datetime.persistence;

import com.zaxxer.hikari.*;
import java.sql.*;
import java.time.*;
import java.util.*;
import org.apache.ibatis.session.*;

public final class SupplementPool {
    private static final Instant T1=Instant.parse("2026-12-31T17:30:00Z"),T2=Instant.parse("2026-07-01T17:30:00Z");
    private static void state(String key,String step,Connection c)throws SQLException{
        Evidence.emit("SUP_POOL_STATE",key,step,String.join("|",Evidence.state(c)),PoolConfigMain.one(c,"SELECT @exp09_init"));
    }
    private static void mapped(SqlSessionFactory f,String id,Instant t,boolean traced)throws Exception{
        // Real transaction boundaries: commit then return; independent logical SqlSession reads.
        String writeId,readId;
        try(SqlSession s=f.openSession(false)){
            state(id,"write",s.getConnection());writeId=PoolConfigMain.one(s.getConnection(),"SELECT CONNECTION_ID()");
            if(traced)Trace.begin(id+"-W");
            try{NativeMain.NATIVE.write(s,Paths.W01,id,t);s.commit();}finally{if(traced)Trace.end();}
        }
        Object v;
        try(SqlSession s=f.openSession(false)){
            state(id,"read",s.getConnection());readId=PoolConfigMain.one(s.getConnection(),"SELECT CONNECTION_ID()");
            if(traced)Trace.begin(id+"-R");
            try{v=NativeMain.NATIVE.read(s,Paths.W01,id);s.commit();}finally{if(traced)Trace.end();}
        }
        Evidence.emit("SUP_POOL_VALUE",id,writeId,readId,Evidence.norm(v));
        try(Connection r=DriverManager.getConnection(Evidence.URL,Evidence.props("K3"));PreparedStatement q=r.prepareStatement("SELECT v_instant FROM exp09_core WHERE id=?")){
            Evidence.emit("SUP_INDEPENDENT_STATE",id,String.join("|",Evidence.state(r)));q.setString(1,id);
            try(ResultSet rs=q.executeQuery()){if(!rs.next())throw new SQLException("independent reader missing");Evidence.emit("SUP_INDEPENDENT_VALUE",id,Evidence.norm(rs.getTimestamp(1)));if(rs.next())throw new SQLException("extra row");}
        }
    }
    private static void configs(String prefix)throws Exception{
        for(String p:new String[]{"P01","P02","P03","P04","P05","P06","P07","P08","P02_FALSE"}){
            for(boolean traced:new boolean[]{true,false}){
                String key=prefix+"-"+p+(traced?"-trace":"-plain");
                try(HikariDataSource d=new HikariDataSource(PoolConfigMain.config(p))){
                    SqlSessionFactory f=NativeMain.factory(traced?Trace.dataSource(d):d);
                    mapped(f,key+"-T1",T1,traced);mapped(f,key+"-T2",T2,traced);
                    Evidence.emit("SUP_POOL_DONE",key);
                }
            }
        }
    }
    private static void dual(String key)throws Exception{
        HikariConfig cfg=PoolConfigMain.config("P02");
        var props=new Properties();props.putAll(cfg.getDataSourceProperties());props.setProperty("connectionTimeZone","-05:00");
        cfg.setDataSourceProperties(props);
        try(HikariDataSource a=new HikariDataSource(PoolConfigMain.config("P02"));HikariDataSource b=new HikariDataSource(cfg);
            Connection x=a.getConnection();Connection y=b.getConnection()){
            state(key,"a-first",x);state(key,"b-first",y);
            PoolConfigMain.exec(x,"SET SESSION time_zone='+08:00'");
            state(key,"a-polluted",x);state(key,"b-unchanged",y);
            PoolConfigMain.exec(x,"SET SESSION time_zone='+00:00'");
            state(key,"a-restored",x);
            PoolConfigMain.roundtrip(x,key+"-a",T1);PoolConfigMain.roundtrip(y,key+"-b",T1);
        }
        Evidence.emit("SUP_DUAL_END",key);
    }
    private static void natural(String key,boolean idle)throws Exception{
        HikariConfig c=PoolConfigMain.config("P02");c.setMinimumIdle(idle?0:1);c.setMaximumPoolSize(1);
        c.setMaxLifetime(idle?0:30000);c.setIdleTimeout(idle?10000:0);
        try(HikariDataSource pool=new HikariDataSource(c)){
            String old;long start=System.nanoTime();
            try(Connection x=pool.getConnection()){state(key,"initial",x);old=PoolConfigMain.one(x,"SELECT CONNECTION_ID()");}
            Evidence.emit("SUP_NATURAL_CONFIG",key,Long.toString(pool.getMaxLifetime()),Long.toString(pool.getIdleTimeout()),Integer.toString(pool.getMinimumIdle()));
            boolean observed=false;
            for(int n=0;n<45;n++){
                Thread.sleep(1000);int total=pool.getHikariPoolMXBean().getTotalConnections();
                if(idle){
                    Evidence.emit("SUP_NATURAL_POLL",key,Integer.toString(n),Integer.toString(total),"-",Long.toString((System.nanoTime()-start)/1000000));
                    if(total==0){observed=true;break;}
                }else{
                    try(Connection x=pool.getConnection()){
                        String id=PoolConfigMain.one(x,"SELECT CONNECTION_ID()");
                        Evidence.emit("SUP_NATURAL_POLL",key,Integer.toString(n),Integer.toString(total),id,Long.toString((System.nanoTime()-start)/1000000));
                        if(!id.equals(old)){observed=true;break;}
                    }
                }
            }
            try(Connection x=pool.getConnection()){
                state(key,"final",x);String id=PoolConfigMain.one(x,"SELECT CONNECTION_ID()");
                PoolConfigMain.roundtrip(x,key+"-final",T1);
                try(Connection r=DriverManager.getConnection(Evidence.URL,Evidence.props("K3"));PreparedStatement q=r.prepareStatement("SELECT COUNT(*) FROM information_schema.processlist WHERE ID=?")){
                    q.setLong(1,Long.parseLong(old));try(ResultSet rs=q.executeQuery()){if(!rs.next())throw new SQLException("old ID visibility");Evidence.emit("SUP_NATURAL_VISIBLE",key,rs.getString(1));}
                }
                Evidence.emit("SUP_NATURAL_END",key,Boolean.toString(observed),old,id);
            }
        }
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=2||!args[1].matches("[a-z0-9-]+"))throw new IllegalArgumentException("mode prefix");
        SupplementNative.env();
        switch(args[0]){case "configs"->configs(args[1]);case "dual"->dual(args[1]);case "natural"->{natural(args[1]+"-life",false);natural(args[1]+"-idle",true);}default->throw new IllegalArgumentException(args[0]);}
        Evidence.emit("SUP_END",args[0]);
    }
}
