package io.github.valuetodays.datetime.orderquery;

import java.time.Instant;
import java.util.Map;
import org.apache.ibatis.session.SqlSessionFactory;
import org.springframework.boot.*;
import io.github.valuetodays.datetime.persistence.Trace;
import static io.github.valuetodays.datetime.orderquery.OrderQueryMain.*;

/** Supplemental isolated NEG09 boundary fixture. Existing EXP-11 entry points are unchanged. */
public final class QueryClosureMain {
    public static void main(String[] args)throws Exception{
        if(args.length!=1||!args[0].matches("[A-Za-z0-9-]+-ts-NEG09-%"))
            throw new IllegalArgumentException("NEG09_SCOPE");
        var app=new SpringApplication(OrderQueryMain.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        app.setDefaultProperties(Map.of("spring.main.banner-mode","off","logging.level.root","ERROR",
            "mybatis-plus.global-config.banner","false","mybatis-plus.mapper-locations","classpath*:/exp11/*.xml",
            "mybatis-plus.configuration.cache-enabled","false","mybatis-plus.configuration.local-cache-scope","STATEMENT"));
        var start=Instant.parse("2026-12-31T16:00:00Z");
        var end=Instant.parse("2027-01-01T16:00:00Z");
        try(var context=app.run()){
            var f=context.getBean(SqlSessionFactory.class);
            try(var a=f.openSession(false)){
                var c=a.getConnection();var id=state(c,"CLOSURE0")[0];
                QuerySpecialMain.actual(a,"NEG09-normal","ts",args[0],start,end);
                try(var s=c.createStatement()){s.execute("SET SESSION time_zone='-05:00'");}
                try{
                    Trace.begin("CLOSURE_REJECT");
                    try{
                        state(c,"CLOSURE_BAD");
                        throw new IllegalStateException("BAD_SESSION_ACCEPTED");
                    }catch(IllegalStateException ex){
                        if(!"SESSION_CONTRACT".equals(ex.getMessage()))throw ex;
                        emit("PROTECT",id,"REFUSED");
                    }finally{Trace.end();}
                    QuerySpecialMain.actual(a,"NEG09-wrong","ts",args[0],start,end);
                }finally{
                    try(var s=c.createStatement()){s.execute("SET SESSION time_zone='+00:00'");}
                }
                if(!state(c,"CLOSURE1")[0].equals(id))throw new IllegalStateException("GUARD_ID_CHANGED");
                QuerySpecialMain.actual(a,"NEG09-restored","ts",args[0],start,end);
                a.rollback(true);
                emit("CLOSURE_END",id,"OK");
            }
        }
    }
}
