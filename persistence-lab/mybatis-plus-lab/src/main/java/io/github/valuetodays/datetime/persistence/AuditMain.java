package io.github.valuetodays.datetime.persistence;

import org.apache.ibatis.session.*;
import com.baomidou.mybatisplus.core.conditions.update.UpdateWrapper;
import java.sql.*;
import java.time.*;
import java.util.Set;
import java.time.zone.ZoneRulesProvider;

/** Actual mapper calls for the application and database timestamp lifecycle. */
public final class AuditMain {
    private static final Instant T=Instant.parse("2026-12-31T17:30:00Z"), U=T.plusSeconds(60);
    private static final ZoneId B=ZoneId.of("Asia/Shanghai");
    private AuditMain(){}
    private static void count(int n){if(n!=1)throw new IllegalStateException("expected one affected row, got "+n);}
    private static void sql(Connection c,String q)throws SQLException{try(Statement s=c.createStatement()){s.execute(q);}}
    private static String scalar(Connection c,String q)throws SQLException{
        try(Statement s=c.createStatement();ResultSet r=s.executeQuery(q)){
            if(!r.next())throw new SQLException("missing scalar");String v=r.getString(1);
            if(r.next())throw new SQLException("extra scalar");return v;
        }
    }
    private static void appRow(String key,AuditEntity e)throws Exception{
        if(e==null)throw new IllegalStateException("missing app row "+key);
        Evidence.emit("APP_ROW",key,e.getId(),e.getPayload(),Evidence.norm(e.getCreatedAt()),Evidence.norm(e.getUpdatedAt()),
            Evidence.norm(e.getCreatedLocal()),Evidence.norm(e.getUpdatedLocal()),Evidence.norm(e.getWrongType()),Evidence.norm(e.getNoFill()));
        if(!key.endsWith("-memory"))cli(key,e.getId(),true);
    }
    private static void dbRow(String key,DbEntity e)throws Exception{
        if(e==null)throw new IllegalStateException("missing db row "+key);
        Evidence.emit("DB_ROW",key,e.getId(),e.getPayload(),Evidence.norm(e.getCreatedAt()),Evidence.norm(e.getUpdatedAt()),
            Evidence.norm(e.getCreatedLocal()),Evidence.norm(e.getUpdatedLocal()));
        if(!key.endsWith("-memory"))cli(key,e.getId(),false);
    }
    private static void cli(String key,String id,boolean app)throws Exception{
        if(!id.matches("[a-z0-9-]+")||!"1".equals(System.getenv("EXP09_OWNED_M01")))throw new IllegalStateException("owned lab required");
        String password=java.util.Objects.requireNonNull(System.getenv("EXP09_ROOT_PASSWORD"));
        String query="SET SESSION time_zone='+00:00'; SELECT id,payload,CAST(created_at AS CHAR),CAST(updated_at AS CHAR),CAST(created_local AS CHAR),CAST(updated_local AS CHAR)"+(app?",CAST(wrong_type AS CHAR),CAST(no_fill AS CHAR)":"")+" FROM datetime_lab."+(app?"exp09_app_audit":"exp09_db_audit")+" WHERE id='"+id+"'";
        ProcessBuilder pb=new ProcessBuilder("docker","exec","-e","MYSQL_PWD","datetime-lab-m01","mysql","--no-defaults","--no-login-paths","--protocol=socket","--batch","--raw","--skip-column-names","--connect-timeout=5","-u","root","--execute="+query);
        pb.environment().put("MYSQL_PWD",password);pb.redirectErrorStream(true);Process process=pb.start();
        if(!process.waitFor(15,java.util.concurrent.TimeUnit.SECONDS)){process.destroyForcibly();throw new SQLException("audit CLI timeout");}
        String raw=new String(process.getInputStream().readAllBytes(),java.nio.charset.StandardCharsets.UTF_8);
        if(raw.contains(password))throw new IllegalStateException("unexpected credential in CLI output");
        Evidence.emit("AUDIT_CLI",key,query,String.valueOf(process.exitValue()),raw);
        if(process.exitValue()!=0)throw new SQLException("audit CLI failure");
    }
    private static void dynamicMark(String key,String stage){Evidence.emit("DYNAMIC_MARK",key,stage,Long.toString(System.currentTimeMillis()));}
    @FunctionalInterface interface Action{void run()throws Exception;}
    private static void trace(String key,Action x)throws Exception{
        Trace.begin(key);try{x.run();}finally{Trace.end();}
    }
    private static void cfg(AuditFill f,String key,Instant t,ZoneId z,boolean enabled,boolean overwrite){
        f.configure(key,Clock.fixed(t,z),enabled,overwrite);
    }
    public static void run(SqlSessionFactory factory,AuditFill fill,String mode,String prefix,String session)throws Exception{
        if(!prefix.matches("[a-z0-9-]+")||!Set.of("+00:00","+08:00","-05:00").contains(session))throw new IllegalArgumentException("unsafe fixture");
        Evidence.emit("AUDIT_ENV",ZoneId.systemDefault().getId(),System.getProperty("java.runtime.version"),System.getProperty("java.vendor"),ZoneRulesProvider.getVersions("America/New_York").lastKey());
        try(SqlSession s=factory.openSession(true)){
            Connection c=s.getConnection();Evidence.emit("AUDIT_START",Evidence.state(c));
            if(mode.equals("app"))app(s,fill,prefix);
            else if(mode.equals("db"))db(s,c,prefix,session);
            else throw new IllegalArgumentException("bad mode");
            Evidence.emit("AUDIT_END_STATE",Evidence.state(c));
        }
        Evidence.emit("AUDIT_END",prefix,mode);
    }
    private static void app(SqlSession s,AuditFill f,String p)throws Exception{
        AuditMapper m=s.getMapper(AuditMapper.class);
        for(String scenario:new String[]{"fresh","loaded","overwrite","explicit","disabled","wrong-zone","wrapper","custom","dynamic"}){
            String id=p+"-"+scenario,key=id+"-insert";AuditEntity e=AuditEntity.of(id,"a");
            ZoneId z=scenario.equals("wrong-zone")?ZoneId.systemDefault():B;
            boolean enabled=!scenario.equals("disabled");
            cfg(f,key,T,z,enabled,false);
            if(scenario.equals("explicit")){e.setCreatedAt(T.minusSeconds(30));e.setCreatedLocal(LocalDateTime.ofInstant(T.minusSeconds(30),B));}
            if(scenario.equals("dynamic"))f.configure(key,Clock.system(B),true,false);
            if(scenario.equals("dynamic"))dynamicMark(key,"before");
            if(scenario.equals("custom"))trace(key,()->count(m.customInsert(e)));
            else trace(key,()->count(m.insert(e)));
            if(scenario.equals("dynamic"))dynamicMark(key,"after");
            appRow(key+"-memory",e);appRow(key,m.selectById(id));
            String update=id+"-update";
            if(Set.of("fresh","loaded","overwrite","wrapper","custom").contains(scenario)){
                AuditEntity u=Set.of("loaded","overwrite").contains(scenario)?m.selectById(id):AuditEntity.of(id,"b");
                u.setPayload("b");cfg(f,update,U,B,true,scenario.equals("overwrite"));
                if(scenario.equals("wrapper"))trace(update,()->count(m.update(null,new UpdateWrapper<AuditEntity>().eq("id",id).set("payload","b"))));
                else if(scenario.equals("custom"))trace(update,()->count(m.customUpdate(u)));
                else trace(update,()->count(m.updateById(u)));
                appRow(update,m.selectById(id));
                if(scenario.equals("custom")){
                    String k=id+"-without";cfg(f,k,U.plusSeconds(60),B,true,false);
                    trace(k,()->count(m.withoutEntity(id,"c")));appRow(k,m.selectById(id));
                }
            }
        }
        // Separate API observations; dynamic Instant and LocalDateTime are independent calls.
        Evidence.emit("APP_NOW",Evidence.norm(Instant.now()),Evidence.norm(LocalDateTime.now()));
    }
    private static void setTime(Connection c,Instant t)throws SQLException{
        sql(c,"SET TIMESTAMP="+t.getEpochSecond());
        Evidence.emit("DB_CLOCK",scalar(c,"SELECT CAST(UNIX_TIMESTAMP() AS CHAR)"),scalar(c,"SELECT CAST(UTC_TIMESTAMP(6) AS CHAR)"));
    }
    private static void db(SqlSession s,Connection c,String p,String session)throws Exception{
        DbMapper m=s.getMapper(DbMapper.class);
        sql(c,"SET SESSION time_zone='"+session+"'");
        Evidence.emit("DB_SESSION",Evidence.state(c));
        try{
            for(String scenario:new String[]{"omit","explicit","null","now","utc","changed","noop","preserve","force","required"}){
                String id=p+"-"+scenario,key=id+"-insert";setTime(c,T);
                DbEntity e=DbEntity.of(id);
                if(scenario.equals("explicit")){
                    e.setCreatedAt(T.minusSeconds(30));e.setUpdatedAt(T.minusSeconds(30));
                    e.setCreatedLocal(LocalDateTime.ofInstant(T.minusSeconds(30),ZoneId.of(session)));
                    e.setUpdatedLocal(e.getCreatedLocal());
                }
                if(scenario.equals("required")){
                    try{trace(key,()->m.requiredNull(id));throw new IllegalStateException("required NULL accepted");}
                    catch(org.apache.ibatis.exceptions.PersistenceException ex){Evidence.emit("DB_REJECT",key,Evidence.diagnostics(ex));}
                    continue;
                }
                switch(scenario){
                    case "null"->trace(key,()->count(m.explicitNull(id)));
                    case "now"->trace(key,()->count(m.nowValue(id)));
                    case "utc"->trace(key,()->count(m.utcValue(id)));
                    default->trace(key,()->count(m.insert(e)));
                }
                if(Set.of("omit","explicit").contains(scenario))dbRow(key+"-memory",e);
                dbRow(key,m.selectById(id));
                if(Set.of("changed","noop","preserve","force").contains(scenario)){
                    setTime(c,U);String k=id+"-update";
                    switch(scenario){
                        case "changed"->trace(k,()->count(m.payload(id,"b")));
                        case "noop"->trace(k,()->{int n=m.payload(id,"a");if(n<0||n>1)throw new IllegalStateException("no-op count");});
                        case "preserve"->trace(k,()->count(m.preserveUpdate(id)));
                        case "force"->trace(k,()->count(m.forceUpdate(id)));
                    }
                    dbRow(k,m.selectById(id));
                }
            }
            sql(c,"SET TIMESTAMP=0");
            String id=p+"-dynamic",key=id+"-insert";
            dynamicMark(key,"before");trace(key,()->count(m.insert(DbEntity.of(id))));dynamicMark(key,"after");dbRow(key,m.selectById(id));
        }finally{sql(c,"SET TIMESTAMP=0");sql(c,"SET SESSION time_zone='+00:00'");}
    }
}
