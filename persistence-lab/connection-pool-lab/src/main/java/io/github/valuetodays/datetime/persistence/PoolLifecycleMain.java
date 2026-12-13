package io.github.valuetodays.datetime.persistence;

import com.zaxxer.hikari.*;
import java.nio.charset.StandardCharsets;
import java.sql.*;
import java.time.Instant;
import java.util.Set;
import java.util.concurrent.TimeUnit;

/** Controlled Global change and KILL on the owned experiment instance.
 * CLI actions are fixed, and the runner must already have established resource ownership.
 */
public final class PoolLifecycleMain {
    private static final Instant T=Instant.parse("2026-12-31T17:30:00Z");
    private static final Set<String> ZONES=Set.of("+00:00","+08:00","-05:00");
    private PoolLifecycleMain(){}
    private static String admin(String key,String sql)throws Exception{
        // Never accept arbitrary SQL or external endpoints.
        if(!sql.matches("SET GLOBAL time_zone='[+-][0-9]{2}:[0-9]{2}'|KILL CONNECTION [0-9]+|SELECT COUNT\\(\\*\\) FROM information_schema.processlist WHERE ID=[0-9]+"))
            throw new IllegalArgumentException("unsupported admin fixture");
        String password=System.getenv("EXP09_ROOT_PASSWORD");
        if(password==null||!"1".equals(System.getenv("EXP09_OWNED_M01")))throw new IllegalStateException("owned m01 required");
        ProcessBuilder pb=new ProcessBuilder("docker","exec","-e","MYSQL_PWD","datetime-lab-m01","mysql",
                "--no-defaults","--no-login-paths","--protocol=socket","--batch","--raw","--skip-column-names","--connect-timeout=5","-u","root","--execute="+sql);
        pb.environment().put("MYSQL_PWD",password);pb.redirectErrorStream(true);
        Process p=pb.start();
        if(!p.waitFor(15,TimeUnit.SECONDS)){p.destroyForcibly();throw new SQLException("admin CLI timeout");}
        String raw=new String(p.getInputStream().readAllBytes(),StandardCharsets.UTF_8);
        if(raw.contains(password))throw new IllegalStateException("unexpected credential in CLI output");
        Evidence.emit("ADMIN",key,sql,String.valueOf(p.exitValue()),raw);
        if(p.exitValue()!=0)throw new SQLException("admin fixture failed");
        return raw.strip();
    }
    private static String cid(Connection c)throws SQLException{
        String v=PoolConfigMain.one(c,"SELECT CONNECTION_ID()");
        if(!v.matches("[1-9][0-9]*"))throw new SQLException("invalid id");
        return v;
    }
    private static void absent(String key,String id)throws Exception{
        for(int i=0;i<30;i++){
            if(admin(key,"SELECT COUNT(*) FROM information_schema.processlist WHERE ID="+id).equals("0"))return;
            Thread.sleep(100);
        }
        throw new SQLException("killed connection remained visible");
    }
    private static void run(String prefix,String original,String next,String strategy)throws Exception{
        String key=prefix+"-"+strategy;
        HikariConfig cfg=PoolConfigMain.config(strategy);cfg.setMinimumIdle(0);cfg.setMaximumPoolSize(2);
        try(HikariDataSource pool=new HikariDataSource(cfg);Connection old=pool.getConnection()){
            PoolConfigMain.state(key,"old-before",old);String oldId=cid(old);
            if(!admin(key,"SELECT COUNT(*) FROM information_schema.processlist WHERE ID="+oldId).equals("1"))
                throw new SQLException("old connection not visible");
            admin(key,"SET GLOBAL time_zone='"+next+"'");
            try{
                PoolConfigMain.state(key,"old-after",old);
                PoolConfigMain.roundtrip(old,key+"-old",T);
                try(Connection second=pool.getConnection()){
                    String secondId=cid(second);
                    if(secondId.equals(oldId))throw new SQLException("not a second physical connection");
                    PoolConfigMain.state(key,"new",second);PoolConfigMain.roundtrip(second,key+"-new",T);
                    admin(key,"KILL CONNECTION "+oldId);absent(key,oldId);
                    try(Statement st=old.createStatement();ResultSet rs=st.executeQuery("SELECT 1")){
                        throw new IllegalStateException("killed connection still usable");
                    }catch(SQLException ex){Evidence.emit("KILLED_ERROR",key,Evidence.diagnostics(ex));}
                    old.close();
                    try(Connection replacement=pool.getConnection()){
                        String id=cid(replacement);
                        if(id.equals(oldId)||id.equals(secondId))throw new SQLException("replacement not new");
                        PoolConfigMain.state(key,"replacement",replacement);
                        PoolConfigMain.roundtrip(replacement,key+"-replacement",T);
                    }
                }
            }finally{admin(key,"SET GLOBAL time_zone='"+original+"'");}
        }
        Evidence.emit("LIFE_END",key);
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=2||!args[0].matches("[a-z0-9-]+")||!ZONES.contains(args[1]))throw new IllegalArgumentException("prefix/global");
        String next=args[1].equals("+08:00")?"-05:00":"+08:00";
        Evidence.emit("LIFE_ENV",java.time.ZoneId.systemDefault().getId(),System.getProperty("java.runtime.version"),
                System.getProperty("java.vendor"),java.time.zone.ZoneRulesProvider.getVersions("America/New_York").lastKey());
        for(String p:new String[]{"P01","P02","P03","P04","P05"})run(args[0],args[1],next,p);
        Evidence.emit("LIFE_BATCH_END",args[0]);
    }
}
