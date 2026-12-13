package io.github.valuetodays.datetime.persistence;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.UpdateWrapper;
import java.time.Instant;
import org.apache.ibatis.session.*;
import java.util.function.Supplier;

/** Actual BaseMapper/Wrapper/XML paths. Each mutation is followed by an independent framework read. */
public final class SpecialMain {
    private static final Instant T=Instant.parse("2026-12-31T17:30:00Z"), U=T.plusSeconds(60);
    private static final String MAPPING="javaType=java.time.Instant,jdbcType=BIGINT,typeHandler="+Handlers.EpochMillis.class.getName();
    private static final String DT_MAPPING="javaType=java.time.Instant,jdbcType=TIMESTAMP,typeHandler="+Handlers.UtcDatetime.class.getName();
    private SpecialMain(){}
    private static void count(int n){if(n!=1)throw new IllegalStateException("count "+n);}
    private static void step(String key,Runnable x){
        Trace.begin(key);try{x.run();}finally{Trace.end();}
    }
    private static void read(String key,Supplier<SpecialEntity> read){
        Trace.begin(key);
        try{SpecialEntity e=read.get();if(e==null)throw new IllegalStateException("missing "+key);
            Evidence.emit("SPECIAL_ROW",key,e.getId(),e.getPayload(),Evidence.norm(e.getTs()),Evidence.norm(e.getEpochMs()),Evidence.norm(e.getUtcDt()));
        }finally{Trace.end();}
    }
    private static void query(String key,Supplier<Long> query,boolean control){
        Trace.begin(key);
        try{Evidence.emit("SPECIAL_QUERY",key,"OK",String.valueOf(query.get()));}
        catch(org.apache.ibatis.exceptions.PersistenceException e){if(!control)throw e;Evidence.emit("SPECIAL_QUERY",key,"ERROR",Evidence.diagnostics(e));}
        finally{Trace.end();}
    }
    public static void run(SqlSessionFactory f,String prefix)throws Exception{
        if(!prefix.matches("[a-z0-9-]+"))throw new IllegalArgumentException("prefix");
        Evidence.emit("SPECIAL_ENV",java.time.ZoneId.systemDefault().getId(),System.getProperty("java.runtime.version"),System.getProperty("java.vendor"),java.time.zone.ZoneRulesProvider.getVersions("America/New_York").lastKey());
        try(SqlSession s=f.openSession(true)){
            Evidence.emit("SPECIAL_STATE",Evidence.state(s.getConnection()));
            SpecialMapper m=s.getMapper(SpecialMapper.class);SpecialNoMapMapper n=s.getMapper(SpecialNoMapMapper.class);
            String a=prefix+"-base",b=prefix+"-entity",c=prefix+"-wrapper",d=prefix+"-xml",seed=prefix+"-seed",e=prefix+"-nomap";
            step(a+"-insert",()->count(m.insert(SpecialEntity.of(a,"a",T))));
            read(a+"-read",()->m.selectById(a));
            step(a+"-update",()->count(m.updateById(SpecialEntity.of(a,"b",U))));
            read(a+"-updated",()->m.selectById(a));
            step(b+"-insert",()->count(m.insert(SpecialEntity.of(b,"a",T))));
            SpecialEntity change=SpecialEntity.of(null,"b",U);
            step(b+"-update",()->count(m.update(change,new UpdateWrapper<SpecialEntity>().eq("id",b))));
            read(b+"-updated",()->m.selectById(b));
            step(c+"-insert",()->count(m.insert(SpecialEntity.of(c,"a",T))));
            step(c+"-update",()->count(m.update(null,new UpdateWrapper<SpecialEntity>().eq("id",c)
                    .set("payload","b").set("ts",U).set("epoch_ms",U,MAPPING).set("utc_dt",U,DT_MAPPING))));
            read(c+"-updated",()->m.selectById(c));
            query(prefix+"-eq-ts",()->m.selectCount(new QueryWrapper<SpecialEntity>().eq("id",seed).eq("ts",T)),false);
            query(prefix+"-eq-explicit",()->m.selectCount(new QueryWrapper<SpecialEntity>().eq("id",seed).apply("epoch_ms = {0,"+MAPPING+"}",T)),false);
            query(prefix+"-eq-default",()->m.selectCount(new QueryWrapper<SpecialEntity>().eq("id",seed).eq("epoch_ms",T)),true);
            step(d+"-insert",()->count(m.xmlInsert(SpecialEntity.of(d,"a",T))));
            read(d+"-read",()->m.xmlRead(d));
            step(d+"-update",()->count(m.xmlUpdate(SpecialEntity.of(d,"b",U))));
            read(d+"-updated",()->m.xmlRead(d));
            step(e+"-insert",()->count(n.insert(SpecialNoMap.of(e,"a",T))));
            Trace.begin(e+"-read");
            try{
                SpecialNoMap v=n.selectById(e);
                if(v==null)throw new IllegalStateException("missing row");
                Evidence.emit("SPECIAL_NOMAP",e+"-read","OK",Evidence.norm(v.getEpochMs()));
            }catch(org.apache.ibatis.exceptions.PersistenceException ex){Evidence.emit("SPECIAL_NOMAP",e+"-read","ERROR",Evidence.diagnostics(ex));}
            finally{Trace.end();}
            read(e+"-correct",()->m.selectById(e));
            Evidence.emit("SPECIAL_END_STATE",Evidence.state(s.getConnection()));
        }
        Evidence.emit("SPECIAL_END",prefix);
    }
}
