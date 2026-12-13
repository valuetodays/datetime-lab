package io.github.valuetodays.datetime.order;

import java.sql.*;
import java.time.*;
import java.time.zone.ZoneRulesProvider;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;
import javax.sql.DataSource;
import com.zaxxer.hikari.*;
import org.apache.ibatis.session.*;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.*;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.context.annotation.*;
import io.github.valuetodays.datetime.lab.business.*;
import io.github.valuetodays.datetime.persistence.*;

@SpringBootConfiguration
@EnableAutoConfiguration
@MapperScan(basePackageClasses=OrderMapper.class,annotationClass=org.apache.ibatis.annotations.Mapper.class)
public class OrderMain {
    static final String NULL="<NULL>";
    private static String config="K3";
    @Bean(destroyMethod="close") public HikariDataSource physicalPool(){
        HikariConfig c=new HikariConfig();c.setJdbcUrl(Evidence.URL);c.setDataSourceProperties(Evidence.props(config));
        c.setMaximumPoolSize(2);c.setMinimumIdle(0);c.setPoolName("exp10-order");return new HikariDataSource(c);
    }
    @Bean @Primary public DataSource dataSource(HikariDataSource pool){return Trace.dataSource(pool);}
    static void emit(String kind,String... values){Evidence.emit(kind,values);}
    static void event(String kind,String key,String[] values){
        String[] a=new String[values.length+1];a[0]=key;System.arraycopy(values,0,a,1,values.length);emit(kind,a);
    }
    static boolean utc(String v){return Set.of("UTC","GMT","Etc/UTC","Z","+00:00","GMT+00:00").contains(v);}
    static String[] state(Connection c,String key,String role,boolean require)throws SQLException{
        String[] s=Evidence.state(c);event("STATE",key,join(new String[]{role},s));
        if(require&&(!utc(s[3])||!utc(s[7])||!s[8].equals("UTC")||!s[9].equals("true")||!s[10].equals("true")))
            throw new IllegalStateException("SESSION_CONTRACT");
        return s;
    }
    static String[] join(String[] a,String[] b){String[] out=Arrays.copyOf(a,a.length+b.length);System.arraycopy(b,0,out,a.length,b.length);return out;}
    static void precision(Instant t){if(t.getNano()%1000!=0)throw new IllegalArgumentException("PRECISION_UNSUPPORTED");}
    static OrderTimeService service(Instant t,ZoneId z){return new OrderTimeService(Clock.fixed(t,ZoneOffset.UTC),z,Duration.ofMinutes(30));}
    static OrderRow select(OrderMapper m,String s,String id){return switch(s){case "ts"->m.selectTs(id);case "dt"->m.selectDt(id);case "us"->m.selectUs(id);default->throw new IllegalArgumentException(s);};}
    static int insert(OrderMapper m,String s,OrderRow r){return switch(s){case "ts"->m.insertTs(r);case "dt"->m.insertDt(r);case "us"->m.insertUs(r);default->throw new IllegalArgumentException(s);};}
    static int pay(OrderMapper m,String s,OrderRow r){return switch(s){case "ts"->m.payTs(r);case "dt"->m.payDt(r);case "us"->m.payUs(r);default->throw new IllegalArgumentException(s);};}
    static LocalDate expectedDate(Order o){return service(o.createdAt(),o.businessTimeZone()).settlementDate(o).orElse(null);}
    static Order verified(OrderRow r){
        if(r==null)throw new IllegalStateException("MISSING_ORDER");
        Order o=r.order();if(!Objects.equals(expectedDate(o),r.settlement))throw new IllegalStateException("SETTLEMENT_MISMATCH");return o;
    }
    static String[] values(OrderRow r){
        if(r==null)return new String[]{NULL,NULL,NULL,NULL,NULL,NULL};
        return new String[]{r.id,Evidence.norm(r.created),Evidence.norm(r.expired),Evidence.norm(r.paid),Evidence.norm(r.settlement),r.zone};
    }
    static String[] expiry(Order o){
        Instant d=o.expiredAt();var s=service(d,o.businessTimeZone());
        return new String[]{String.valueOf(s.isExpired(o,d.minusNanos(1))),String.valueOf(s.isExpired(o,d)),String.valueOf(s.isExpired(o,d.plusNanos(1)))};
    }
    static Instant readInstant(ResultSet r,String col,String s)throws SQLException{
        return switch(s){
            case "ts" -> {Timestamp t=r.getTimestamp(col);yield t==null?null:t.toInstant();}
            case "dt" -> {LocalDateTime t=r.getObject(col,LocalDateTime.class);yield t==null?null:t.toInstant(ZoneOffset.UTC);}
            case "us" -> {long u=r.getLong(col);yield r.wasNull()?null:Instant.ofEpochSecond(Math.floorDiv(u,1000000L),Math.floorMod(u,1000000L)*1000);}
            default -> throw new IllegalArgumentException(s);
        };
    }
    static OrderRow raw(Connection c,String s,String id)throws SQLException{
        if(!Set.of("ts","dt","us").contains(s))throw new IllegalArgumentException(s);
        try(var p=c.prepareStatement("SELECT order_id,created_at,expired_at,paid_at,settlement_date,business_time_zone FROM exp10_order_"+s+" WHERE order_id=?")){
            p.setString(1,id);try(var r=p.executeQuery()){
                if(!r.next())return null;
                var x=new OrderRow();x.id=r.getString(1);x.created=readInstant(r,"created_at",s);x.expired=readInstant(r,"expired_at",s);x.paid=readInstant(r,"paid_at",s);
                x.settlement=r.getObject("settlement_date",LocalDate.class);x.zone=r.getString("business_time_zone");
                if(r.next())throw new SQLException("duplicate order");return x;
            }
        }
    }
    static final class CountingClock extends Clock {
        final Instant value;final AtomicInteger reads=new AtomicInteger();
        CountingClock(Instant value){this.value=value;}
        public ZoneId getZone(){return ZoneOffset.UTC;}
        public Clock withZone(ZoneId z){return Clock.fixed(value,z);}
        public Instant instant(){reads.incrementAndGet();return value;}
    }
    // TSV: checkpoint key, contract, physical id, action, fixed creation, payment, business zone.
    static void execute(SqlSessionFactory factory,String line)throws Exception{
        String[] a=line.split("\t",-1);if(a.length!=7)throw new IllegalArgumentException("wire");
        String key=a[0],s=a[1],id=a[2],action=a[3];Instant created=Instant.parse(a[4]);
        Instant payment=a[5].equals(NULL)?null:Instant.parse(a[5]);ZoneId zone=ZoneId.of(a[6]);
        String outcome="OK";int count=0,clockReads=0;String writerId;
        try(SqlSession w=factory.openSession(false)){
            var wc=w.getConnection();writerId=state(wc,key,"W",!config.equals("BAD"))[0];
            var m=w.getMapper(OrderMapper.class);
            Trace.begin(key+"/W");
            try{
                if(action.equals("CREATE")){
                    var clock=new CountingClock(created);
                    var o=new OrderTimeService(clock,zone,Duration.ofMinutes(30)).create(id);
                    clockReads=clock.reads.get();precision(o.createdAt());precision(o.expiredAt());
                    count=insert(m,s,new OrderRow(o,null));
                }else if(action.equals("PAY")){
                    var o=verified(select(m,s,id));precision(Objects.requireNonNull(payment));
                    var paid=service(o.createdAt(),o.businessTimeZone()).markPaid(o,payment);
                    count=pay(m,s,new OrderRow(paid,expectedDate(paid)));
                }else if(!Set.of("NOP","READ").contains(action))throw new IllegalArgumentException("unknown action "+action);
                if((action.equals("CREATE")||action.equals("PAY"))&&count!=1)throw new IllegalStateException("DML count");
                w.commit(true);emit("TX",key,"COMMIT",writerId);
            }catch(IllegalArgumentException|IllegalStateException e){
                // Only domain/precision errors qualify as expected business rejects. Mapping/SQL errors propagate.
                if("PRECISION_UNSUPPORTED".equals(e.getMessage()))outcome="PRECISION";
                else if("Payment must be within the order validity window".equals(e.getMessage()))outcome="WINDOW";
                else if("Order already paid".equals(e.getMessage()))outcome="DUPLICATE";
                else throw e;
                w.rollback(true);emit("TX",key,"ROLLBACK",writerId);
                emit("REJECT",key,e.getClass().getName(),e.getMessage());
            }finally{Trace.end();}
            emit("OP",key,action,outcome,String.valueOf(count),String.valueOf(clockReads));
            // Writer remains physically borrowed until application reader has completed.
            try(SqlSession r=factory.openSession(false)){
                String rid=state(r.getConnection(),key,"A",!config.equals("BAD"))[0];
                if(rid.equals(writerId))throw new IllegalStateException("reader reused writer");
                Trace.begin(key+"/A");
                try{
                    var row=select(r.getMapper(OrderMapper.class),s,id);
                    String status="OK";String[] b={NULL,NULL,NULL};
                    if(row==null)status="MISSING";
                    else {
                        try{b=expiry(verified(row));}
                        catch(IllegalStateException e){if(!"SETTLEMENT_MISMATCH".equals(e.getMessage()))throw e;status="INVALID_SETTLEMENT";}
                    }
                    event("APP",key,join(new String[]{status},join(values(row),b)));
                    r.commit(true);
                }finally{Trace.end();}
                try(Connection jdbc=DriverManager.getConnection(Evidence.URL,Evidence.props("K3"))){
                    String jid=state(jdbc,key,"J",true)[0];if(jid.equals(rid)||jid.equals(writerId))throw new IllegalStateException("not independent");
                    event("JDBC",key,values(raw(jdbc,s,id)));
                }
            }
        }
    }
    static void environment(){
        emit("ENV",ZoneId.systemDefault().getId(),System.getProperty("java.runtime.version"),System.getProperty("java.vendor"),
            ZoneRulesProvider.getVersions("UTC").lastKey(),config);
        for(Class<?> c:List.of(SpringApplication.class,com.baomidou.mybatisplus.core.MybatisConfiguration.class,
            SqlSessionFactory.class,org.mybatis.spring.SqlSessionTemplate.class,HikariDataSource.class,
            com.mysql.cj.jdbc.Driver.class,com.google.protobuf.Message.class))
            emit("CLASS",c.getName(),c.getProtectionDomain().getCodeSource().getLocation().toString());
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=2||!Set.of("K3","BAD").contains(args[0]))throw new IllegalArgumentException("K3|BAD input.tsv");
        config=args[0];environment();
        SpringApplication app=new SpringApplication(OrderMain.class);app.setWebApplicationType(WebApplicationType.NONE);
        app.setDefaultProperties(Map.of("spring.main.banner-mode","off","logging.level.root","ERROR","mybatis-plus.global-config.banner","false",
            "mybatis-plus.mapper-locations","classpath*:/mapper/**/*.xml","mybatis-plus.configuration.cache-enabled","false","mybatis-plus.configuration.local-cache-scope","STATEMENT"));
        try(var context=app.run()){
            var f=context.getBean(SqlSessionFactory.class);
            var lines=Files.readAllLines(Path.of(args[1]));
            for(String line:lines)execute(f,line);
            emit("END",String.valueOf(lines.size()));
        }
    }
}
