package io.github.valuetodays.datetime.persistence;

import com.zaxxer.hikari.*;
import java.sql.*;
import java.time.Instant;
import java.util.Set;
import org.apache.ibatis.session.*;

/** Pair identical pool mechanisms with and without JDBC recording proxy. */
public final class ClosurePool {
    private static final Instant T=Instant.parse("2026-12-31T17:30:00Z");
    private static String id(Connection c)throws SQLException{return PoolConfigMain.one(c,"SELECT CONNECTION_ID()");}
    private static void state(String key,String step,Connection c)throws SQLException{
        Evidence.emit("FINAL_POOL_STATE",key,step,String.join("|",Evidence.state(c)),PoolConfigMain.one(c,"SELECT @exp09_init"));
    }
    private static void mapped(SqlSession s,String key,boolean traced)throws Exception{
        if(traced)Trace.begin(key+"-W");try{NativeMain.NATIVE.write(s,Paths.W01,key,T);}finally{if(traced)Trace.end();}
        Object v;
        if(traced)Trace.begin(key+"-R");try{v=NativeMain.NATIVE.read(s,Paths.W01,key);}finally{if(traced)Trace.end();}
        Evidence.emit("FINAL_POOL_VALUE",key,Evidence.norm(v));
    }
    private static String independent(Connection c,String key)throws SQLException{
        try(PreparedStatement q=c.prepareStatement("SELECT v_instant FROM exp09_core WHERE id=?")){
            q.setString(1,key);
            try(ResultSet r=q.executeQuery()){if(!r.next())throw new SQLException("missing independent row");String v=Evidence.norm(r.getTimestamp(1));if(r.next())throw new SQLException("extra row");return v;}
        }
    }
    private static String visible(Connection c,String old)throws SQLException{
        if(!old.matches("[1-9][0-9]*"))throw new SQLException("invalid ID");
        return PoolConfigMain.one(c,"SELECT COUNT(*) FROM information_schema.processlist WHERE ID="+old);
    }
    private static void gone(Connection c,String key,String old)throws Exception{
        for(int i=0;i<30;i++){
            String n=visible(c,old);Evidence.emit("FINAL_VISIBILITY",key,Integer.toString(i),old,n);
            if(n.equals("0"))return;Thread.sleep(100);
        }
        throw new SQLException("old owned session still visible");
    }
    private static void run(String key,boolean traced,boolean kill)throws Exception{
        try(HikariDataSource pool=new HikariDataSource(PoolConfigMain.config("P02"));
            Connection reader=DriverManager.getConnection(Evidence.URL,Evidence.props("K3"))){
            SqlSessionFactory f=NativeMain.factory(traced?Trace.dataSource(pool):pool);
            Evidence.emit("FINAL_READER_STATE",key,String.join("|",Evidence.state(reader)));
            String old;
            try(SqlSession s=f.openSession(true)){
                Connection c=s.getConnection();old=id(c);state(key,"initial",c);
                PoolConfigMain.exec(c,"SET SESSION time_zone='-05:00', @exp09_init='changed'");
                state(key,"polluted",c);
            }
            try(SqlSession s=f.openSession(true)){
                Connection c=s.getConnection();state(key,"reborrow",c);
                if(!old.equals(id(c)))throw new SQLException("expected same physical ID");
                mapped(s,key+"-polluted",traced);
                Evidence.emit("FINAL_INDEPENDENT",key+"-polluted",independent(reader,key+"-polluted"));
                String present=visible(reader,old);Evidence.emit("FINAL_PRESENT",key,old,present);
                if(!present.equals("1"))throw new SQLException("owned old connection absent");
                if(kill){
                    // This observer has the same restricted lab account; MySQL permits
                    // terminating one's own sessions. Only the ID just obtained from this pool is used.
                    PoolConfigMain.exec(reader,"KILL CONNECTION "+old);Evidence.emit("FINAL_KILL",key,old);
                    gone(reader,key,old);
                    try(Statement q=c.createStatement();ResultSet r=q.executeQuery("SELECT 1")){
                        throw new IllegalStateException("killed connection still usable");
                    }catch(SQLException ex){Evidence.emit("FINAL_KILLED_ERROR",key,Evidence.diagnostics(ex));}
                }
            }
            if(!kill){pool.getHikariPoolMXBean().softEvictConnections();Evidence.emit("FINAL_EVICT",key,old);gone(reader,key,old);}
            try(SqlSession s=f.openSession(true)){
                Connection c=s.getConnection();state(key,"replacement",c);
                if(old.equals(id(c)))throw new SQLException("expected replacement");
                mapped(s,key+"-replacement",traced);
                Evidence.emit("FINAL_INDEPENDENT",key+"-replacement",independent(reader,key+"-replacement"));
            }
        }
        Evidence.emit("FINAL_POOL_DONE",key);
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=1||!args[0].matches("[a-z0-9-]+"))throw new IllegalArgumentException("prefix");
        SupplementNative.env();
        for(String mechanism:new String[]{"evict","kill"})for(String mode:new String[]{"trace","plain"})
            run(args[0]+"-"+mechanism+"-"+mode,mode.equals("trace"),mechanism.equals("kill"));
        Evidence.emit("FINAL_END",args[0]);
    }
}
