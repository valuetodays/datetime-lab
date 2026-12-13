package io.github.valuetodays.datetime.orderquery;

import io.github.valuetodays.datetime.lab.business.OrderTimeService;
import io.github.valuetodays.datetime.order.OrderRow;
import io.github.valuetodays.datetime.persistence.Evidence;
import io.github.valuetodays.datetime.persistence.Trace;
import org.apache.ibatis.session.*;
import org.springframework.boot.*;
import java.nio.file.*;
import java.sql.*;
import java.time.*;
import java.util.*;

import static io.github.valuetodays.datetime.orderquery.OrderQueryMain.*;

/** APP, full seed reads, explicit precision and connection protection; isolated EXP-11 entry. */
public final class QuerySpecialMain {
    static final String NS=QuerySeedMapper.class.getName()+".";
    static final String NIL="<NULL>";
    static final String[] STORAGE={"ts","dt","us"};
    static String suffix(String s){return switch(s){case "ts"->"Ts";case "dt"->"Dt";case "us"->"Us";default->throw new IllegalArgumentException("STORAGE");};}
    static Instant parseInstant(String s){return s.equals(NIL)?null:Instant.parse(s);}
    static void emitRow(String role,String s,OrderRow row){
        emit("FULL",role,s,row.id,Evidence.norm(row.created),Evidence.norm(row.expired),
                Evidence.norm(row.paid),Evidence.norm(row.settlement),row.zone);
    }
    static Instant readInstant(ResultSet r,String column,String s)throws SQLException{
        return switch(s){
            case "ts"->{Timestamp x=r.getTimestamp(column);yield x==null?null:x.toInstant();}
            case "dt"->{LocalDateTime x=r.getObject(column,LocalDateTime.class);yield x==null?null:x.toInstant(ZoneOffset.UTC);}
            case "us"->{long x=r.getLong(column);yield r.wasNull()?null:QueryBounds.fromMicros(x);}
            default->throw new IllegalArgumentException("STORAGE");
        };
    }
    static void write(SqlSessionFactory f,List<String> lines)throws Exception{
        try(var w=f.openSession(false)){
            String id=state(w.getConnection(),"W")[0];
            for(String line:lines){
                String[] a=line.split("\t",-1);
                if(a.length!=5)throw new IllegalArgumentException("APP_WIRE");
                String s=a[0],oid=a[1];
                Instant c=Instant.parse(a[2]),p=parseInstant(a[3]);
                ZoneId z=ZoneId.of(a[4]);
                QueryBounds.validate(c,c);
                if(p!=null)QueryBounds.validate(p,p);
                var service=new OrderTimeService(Clock.fixed(c,ZoneOffset.UTC),z,Duration.ofMinutes(30));
                var o=service.create(oid);
                Trace.begin("WRITE/"+oid);
                try{
                    int n=w.insert(NS+"insert"+suffix(s),new OrderRow(o,null));
                    if(n!=1)throw new IllegalStateException("INSERT_COUNT");
                    emit("WRITE",s,oid,"INSERT",Integer.toString(n));
                    if(p!=null){
                        o=service.markPaid(o,p);
                        n=w.update(NS+"pay"+suffix(s),new OrderRow(o,service.settlementDate(o).orElseThrow()));
                        if(n!=1)throw new IllegalStateException("PAY_COUNT");
                        emit("WRITE",s,oid,"PAY",Integer.toString(n));
                    }
                }finally{Trace.end();}
            }
            w.commit(true);emit("COMMIT",id,Integer.toString(lines.size()));
        }
    }
    static void fullReads(SqlSessionFactory f)throws Exception{
        try(var a=f.openSession(false);var j=DriverManager.getConnection(Evidence.URL,props())){
            j.setAutoCommit(false);
            var x=state(a.getConnection(),"FA");var y=state(j,"FJ");
            if(x[0].equals(y[0]))throw new IllegalStateException("READER_ID");
            for(String s:STORAGE){
                Trace.begin("FULL/"+s);
                try{
                    List<OrderRow> rows=a.selectList(NS+"all"+suffix(s));
                    for(var r:rows){
                        var o=r.order();
                        LocalDate expected=o.paidAt()==null?null:o.paidAt().atZone(o.businessTimeZone()).toLocalDate();
                        if(!Objects.equals(expected,r.settlement))throw new IllegalStateException("SETTLEMENT_MISMATCH");
                        emitRow("A",s,r);
                    }
                    emit("FULL_END","A",s,Integer.toString(rows.size()));
                }finally{Trace.end();}
                String sql="SELECT order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone FROM exp11_order_"+s+" ORDER BY order_id";
                emit("FULL_SQL","J",s,sql);
                int n=0;
                try(var ps=j.prepareStatement(sql);var r=ps.executeQuery()){
                    while(r.next()){
                        var row=new OrderRow();row.id=r.getString("order_id");
                        row.created=readInstant(r,"created_at",s);row.expired=readInstant(r,"expired_at",s);row.paid=readInstant(r,"paid_at",s);
                        row.settlement=r.getObject("settlement_date",LocalDate.class);row.zone=r.getString("business_time_zone");
                        emitRow("J",s,row);n++;
                    }
                    if(ps.getWarnings()!=null)throw new SQLException("READ_WARNING");
                }
                emit("FULL_END","J",s,Integer.toString(n));
            }
            a.rollback(true);j.rollback();
        }
    }
    static Instant floor(Instant t){return QueryBounds.fromMicros(Math.addExact(Math.multiplyExact(t.getEpochSecond(),1000000L),t.getNano()/1000));}
    static Instant ceil(Instant t){return QueryBounds.fromMicros(QueryBounds.ceilMicros(t));}
    static Instant round(Instant t){return floor(t.plusNanos(500));}
    static void reject(SqlSession session,String key,String s,String pattern,Instant a,Instant b){
        Trace.begin(key);
        try{
            try{
                var request=QueryRequest.events(pattern,null,a,b);
                session.selectList(statement("ids",s,"paid"),request);
                throw new IllegalStateException("INVALID_QUERY_ACCEPTED");
            }catch(IllegalArgumentException e){emit("REJECT",key,e.getMessage());}
        }finally{Trace.end();}
    }
    static void actual(SqlSession a,String key,String s,String pattern,Instant lo,Instant hi){
        var p=QueryRequest.events(pattern,null,lo,hi);
        Trace.begin(key);
        try{
            List<String> ids=a.selectList(statement("ids",s,"paid"),p);
            long n=a.selectOne(statement("count",s,"paid"),p);
            emit("PREC_RANGE",key,lo.toString(),hi.toString());
            for(String id:ids)emit("PREC_MEMBER",key,id);
            emit("PREC_COUNT",key,Long.toString(n),Integer.toString(ids.size()));
        }finally{Trace.end();}
    }
    static void precision(SqlSessionFactory f,String prefix)throws Exception{
        try(var a=f.openSession(false)){
            state(a.getConnection(),"P");
            Instant x=Instant.parse("2027-01-01T12:00:00.123456Z");
            for(String s:STORAGE){
                String pat=prefix+s+"-PREC-%";
                reject(a,s+"/null-start",s,pat,null,x);reject(a,s+"/null-end",s,pat,x,null);
                reject(a,s+"/reversed",s,pat,x.plusNanos(1000),x);
                reject(a,s+"/nano-start",s,pat,x.plusNanos(789),x.plusNanos(2000));
                reject(a,s+"/nano-end",s,pat,x,x.plusNanos(1001));
                reject(a,s+"/nano-equal",s,pat,x.plusNanos(1),x.plusNanos(1));
                Instant[][] inputs={{x.plusNanos(789),x.plusNanos(2000)},{x,x.plusNanos(1001)},
                    {x.plusNanos(1),x.plusNanos(999)},{x.plusNanos(1000),x.plusNanos(1000)},
                    {x.plusNanos(1),x.plusNanos(2000)},
                    {Instant.parse("2027-01-01T23:59:59.999999001Z"),Instant.parse("2027-01-02T00:00:00.000001001Z")}};
                for(int i=0;i<inputs.length;i++)actual(a,s+"/ceil-"+i,s,pat,ceil(inputs[i][0]),ceil(inputs[i][1]));
                actual(a,s+"/floor-0",s,pat,floor(inputs[0][0]),floor(inputs[0][1]));
                actual(a,s+"/floor-1",s,pat,floor(inputs[1][0]),floor(inputs[1][1]));
                actual(a,s+"/round-4",s,pat,round(inputs[4][0]),round(inputs[4][1]));
            }
            a.rollback(true);
        }
    }
    static void protection(SqlSessionFactory f,String prefix)throws Exception{
        try(var a=f.openSession(false)){
            Connection c=a.getConnection();String id=state(c,"GUARD0")[0];
            try(var s=c.createStatement()){s.execute("SET SESSION time_zone='-05:00'");}
            Trace.begin("GUARD_REJECT");
            try{
                state(c,"GUARD_BAD");
                throw new IllegalStateException("BAD_SESSION_ACCEPTED");
            }catch(IllegalStateException e){
                if(!"SESSION_CONTRACT".equals(e.getMessage()))throw e;
                emit("PROTECT",id,"REFUSED");
            }finally{Trace.end();}
            try{
                // Explicit negative bypass only: driver still binds UTC, server interprets -05:00.
                actual(a,"ts/mismatch","ts",prefix+"ts-SAMECOUNT-%",Instant.parse("2026-12-31T16:00:00Z"),Instant.parse("2027-01-01T16:00:00Z"));
            }finally{
                try(var s=c.createStatement()){s.execute("SET SESSION time_zone='+00:00'");}
            }
            var end=state(c,"GUARD1");
            if(!end[0].equals(id))throw new IllegalStateException("GUARD_ID_CHANGED");
            a.rollback(true);
        }
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=2||!args[1].matches("[A-Za-z0-9-]+-"))throw new IllegalArgumentException("APP.tsv scope-prefix");
        emit("SPECIAL_ENV",ZoneId.systemDefault().getId(),System.getProperty("java.runtime.version"));
        var app=new SpringApplication(OrderQueryMain.class);app.setWebApplicationType(WebApplicationType.NONE);
        app.setDefaultProperties(Map.of("spring.main.banner-mode","off","logging.level.root","ERROR",
            "mybatis-plus.global-config.banner","false","mybatis-plus.mapper-locations","classpath*:/exp11/*.xml",
            "mybatis-plus.configuration.cache-enabled","false","mybatis-plus.configuration.local-cache-scope","STATEMENT"));
        try(var context=app.run()){
            var f=context.getBean(SqlSessionFactory.class);
            write(f,Files.readAllLines(Path.of(args[0])));
            context.getBean(com.zaxxer.hikari.HikariDataSource.class).getHikariPoolMXBean().softEvictConnections();
            fullReads(f);precision(f,args[1]);protection(f,args[1]);
            emit("SPECIAL_END","OK");
        }
    }
}
