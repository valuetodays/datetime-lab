package io.github.valuetodays.datetime.persistence;

import java.util.Map;
import org.apache.ibatis.session.*;
import org.apache.ibatis.exceptions.PersistenceException;
import org.springframework.boot.*;

/** A true XML resultType path, not BaseMapper's generated result map. */
public final class ClosureMp {
    private static void emit(String key,SpecialEntity e){
        if(e==null)throw new IllegalStateException("missing independent seed");
        Evidence.emit("FINAL_XML_VALUE",key,e.getId(),e.getPayload(),Evidence.norm(e.getTs()),Evidence.norm(e.getEpochMs()),Evidence.norm(e.getUtcDt()));
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=1||!args[0].matches("[a-z0-9-]+"))throw new IllegalArgumentException("prefix");
        String p=args[0];SupplementNative.env();
        SpringApplication app=new SpringApplication(SupplementMp.class);app.setWebApplicationType(WebApplicationType.NONE);
        app.setDefaultProperties(Map.of("spring.main.banner-mode","off","logging.level.root","ERROR","mybatis-plus.global-config.banner","false","mybatis-plus.mapper-locations","classpath*:/mapper/**/*.xml","mybatis-plus.configuration.cache-enabled","false","mybatis-plus.configuration.local-cache-scope","STATEMENT"));
        try(var context=app.run();SqlSession s=context.getBean(SqlSessionFactory.class).openSession(true)){
            Evidence.emit("FINAL_STATE",p,String.join("|",Evidence.state(s.getConnection())));
            ClosureXmlMapper auto=s.getMapper(ClosureXmlMapper.class);SpecialMapper explicit=s.getMapper(SpecialMapper.class);
            Trace.begin(p+"-normal");try{emit(p+"-normal",auto.normal(p));}finally{Trace.end();}
            Trace.begin(p+"-auto");
            try{emit(p+"-auto",auto.automatic(p));}
            catch(PersistenceException e){Evidence.emit("FINAL_XML_REJECT",p+"-auto",Evidence.diagnostics(e));}
            finally{Trace.end();}
            s.clearCache();
            Trace.begin(p+"-explicit");try{emit(p+"-explicit",explicit.xmlRead(p));}finally{Trace.end();}
            Evidence.emit("FINAL_END_STATE",p,String.join("|",Evidence.state(s.getConnection())));
        }
        Evidence.emit("FINAL_END",p);
    }
}
