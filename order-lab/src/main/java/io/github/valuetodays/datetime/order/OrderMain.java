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
        c.setAutoCommit(false);c.setMaximumPoolSize(2);c.setMinimumIdle(0);c.setPoolName("exp10-order");return new HikariDataSource(c);
    }
    @Bean @Primary public DataSource dataSource(HikariDataSource pool){return Trace.dataSource(pool);}
    @Bean public org.apache.ibatis.plugin.Interceptor mappingEvidence(){return new MappingEvidence();}
    static String offsetSeconds(Instant value,ZoneId zone){return value==null?NULL:Integer.toString(zone.getRules().getOffset(value).getTotalSeconds());}
    static void dstEvidence(String key,OrderRow row){
        if(row==null||!"America/New_York".equals(row.zone))return;
        ZoneId zone=ZoneId.of(row.zone);
        emit("DST",key,zone.getId(),offsetSeconds(row.created,zone),offsetSeconds(row.expired,zone),offsetSeconds(row.paid,zone));
    }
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
    static int badPay(OrderMapper m,String s,OrderRow r){return switch(s){case "ts"->m.badPayTs(r);case "dt"->m.badPayDt(r);case "us"->m.badPayUs(r);default->throw new IllegalArgumentException(s);};}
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
                if(Set.of("CREATE","RECOVER","SHIFT","UNIT").contains(action)){
                    var clock=new CountingClock(created);
                    var o=new OrderTimeService(clock,zone,Duration.ofMinutes(30)).create(id);
                    clockReads=clock.reads.get();precision(o.createdAt());precision(o.expiredAt());
                    var row=new OrderRow(o,null);
                    if(action.equals("SHIFT")){row.created=row.created.plusSeconds(28800);row.expired=row.expired.plusSeconds(28800);}
                    if(action.equals("UNIT")){
                        row.created=Instant.ofEpochSecond(Math.floorDiv(row.created.getEpochSecond(),1000000),Math.floorMod(row.created.getEpochSecond(),1000000)*1000);
                        row.expired=Instant.ofEpochSecond(Math.floorDiv(row.expired.getEpochSecond(),1000000),Math.floorMod(row.expired.getEpochSecond(),1000000)*1000);
                    }
                    count=insert(m,s,row);
                }else if(Set.of("PAY","PAY_JVM","PAY_CREATED","PAY_UTC","BAD_UPDATE").contains(action)){
                    var o=verified(select(m,s,id));precision(Objects.requireNonNull(payment));
                    var paid=service(o.createdAt(),o.businessTimeZone()).markPaid(o,payment);
                    var row=new OrderRow(paid,expectedDate(paid));
                    if(action.equals("PAY_JVM"))row.settlement=payment.atZone(ZoneId.systemDefault()).toLocalDate();
                    if(action.equals("PAY_CREATED"))row.settlement=o.createdAt().atZone(o.businessTimeZone()).toLocalDate();
                    if(action.equals("PAY_UTC"))row.settlement=payment.atZone(ZoneOffset.UTC).toLocalDate();
                    if(action.equals("BAD_UPDATE")){row.created=payment;count=badPay(m,s,row);}else count=pay(m,s,row);
                }else if(!Set.of("NOP","READ","BAD_NULL").contains(action))throw new IllegalArgumentException("unknown action "+action);
                if((!Set.of("NOP","READ","BAD_NULL").contains(action))&&count!=1)throw new IllegalStateException("DML count");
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
                    if(action.equals("SHIFT")&&row!=null){row.created=row.created.minusSeconds(28800);row.expired=row.expired.minusSeconds(28800);}
                    String status="OK";String[] b={NULL,NULL,NULL};
                    if(row==null)status="MISSING";
                    else {
                        try{b=expiry(verified(row));}
                        catch(IllegalStateException e){if(!"SETTLEMENT_MISMATCH".equals(e.getMessage()))throw e;status="INVALID_SETTLEMENT";}
                    }
                    event("APP",key,join(new String[]{status},join(values(row),b)));
                    dstEvidence(key,row);
                    r.commit(true);
                }finally{Trace.end();}
                try(Connection jdbc=DriverManager.getConnection(Evidence.URL,Evidence.props("K3"))){
                    String jid=state(jdbc,key,"J",true)[0];if(jid.equals(rid)||jid.equals(writerId))throw new IllegalStateException("not independent");
                    event("JDBC",key,values(raw(jdbc,s,id)));
                    if(action.equals("BAD_NULL")){
                        try(var p=jdbc.prepareStatement("SELECT paid_at FROM exp10_order_us WHERE order_id=?")){
                            p.setString(1,id);try(var rs=p.executeQuery()){
                                if(!rs.next())throw new SQLException("missing null control");
                                long wrong=rs.getLong(1);boolean nullFlag=rs.wasNull();
                                Instant wrongInstant=Instant.ofEpochSecond(Math.floorDiv(wrong,1000000),Math.floorMod(wrong,1000000)*1000);
                                String rejected="false";
                                try{new Order(id,created,created.plusSeconds(1800),wrongInstant,zone);}
                                catch(IllegalArgumentException e){rejected="true";}
                                emit("BAD_NULL",key,Long.toString(wrong),Boolean.toString(nullFlag),wrongInstant.toString(),rejected);
                            }
                        }
                    }
                }
            }
        }
    }
    // Separate mysql process in the fixed local lab container, not the application's connection.
    static void absentCli(String key,String id,String old)throws Exception{
        if(!id.matches("[A-Za-z0-9_-]+"))throw new IllegalArgumentException("bad fixture id");
        String query="SELECT CONNECTION_ID(),@@session.time_zone,@@global.time_zone,@@server_uuid,(SELECT COUNT(*) FROM exp10_order_ts WHERE order_id='"+id+"')";
        var cmd=List.of("docker","exec","-i","-e","MYSQL_PWD","datetime-lab-m01","mysql","--no-defaults","--no-login-paths","--protocol=socket","--batch","--raw","--skip-column-names","--skip-reconnect","-u","root","--execute","SET SESSION time_zone='+00:00'; "+query,"datetime_lab");
        var pb=new ProcessBuilder(cmd).redirectErrorStream(true);
        pb.environment().put("MYSQL_PWD",Objects.requireNonNull(System.getenv("EXP10_ROOT_PASSWORD")));
        var p=pb.start();
        if(!p.waitFor(30,java.util.concurrent.TimeUnit.SECONDS)){p.destroyForcibly();throw new IllegalStateException("CLI timeout");}
        String out=new String(p.getInputStream().readAllBytes(),java.nio.charset.StandardCharsets.UTF_8).strip();
        emit("PROTECT_CLI",key,String.join(" ",cmd),Integer.toString(p.exitValue()),out);
        String[] r=out.split("\\t",-1);
        if(p.exitValue()!=0||r.length!=5||r[0].equals(old)||!r[1].equals("+00:00")||!r[4].equals("0"))throw new IllegalStateException("CLI absent proof "+out);
    }
    static void badProtection(HikariDataSource pool,String key,String id)throws Exception{
        try(Connection c=pool.getConnection()){
            var state=state(c,key,"BAD0",false);
            boolean refused=false;
            try{state(c,key,"BAD_CHECK",true);}
            catch(IllegalStateException e){if(!"SESSION_CONTRACT".equals(e.getMessage()))throw e;refused=true;c.rollback();}
            if(!refused)throw new IllegalStateException("bad config accepted by normal guard");
            emit("BAD_PROTECT",key,"REFUSED",state[0]);
            absentCli(key,id,state[0]);
        }
    }
    static void pollution(HikariDataSource pool,String key,String id)throws Exception{
        String old;
        try(Connection c=pool.getConnection()){
            old=state(c,key,"P0",true)[0];
            try(Statement st=c.createStatement()){st.execute("SET SESSION time_zone='-05:00'");}
            c.commit();
        }
        try(Connection c=pool.getConnection()){
            boolean refused=false;
            String[] st=state(c,key,"P1",false);
            if(!old.equals(st[0])||!st[3].equals("-05:00")||!utc(st[7]))throw new IllegalStateException("pollution not reproduced");
            try{state(c,key,"P_CHECK",true);}catch(IllegalStateException e){
                if(!"SESSION_CONTRACT".equals(e.getMessage()))throw e;refused=true;c.rollback();
            }
            if(!refused)throw new IllegalStateException("polluted connection accepted");
            try(var p=c.prepareStatement("SELECT COUNT(*) FROM exp10_order_ts WHERE order_id=?")){
                p.setString(1,id);try(var r=p.executeQuery()){
                    if(!r.next()||r.getInt(1)!=0)throw new IllegalStateException("polluted path changed data");
                    emit("PROTECT",key,"REFUSED",old,Integer.toString(r.getInt(1)));
                }
            }
        }
        absentCli(key,id,old);
        pool.getHikariPoolMXBean().softEvictConnections();
        try(Connection c=pool.getConnection()){
            String fresh=state(c,key,"P2",true)[0];
            if(fresh.equals(old))throw new IllegalStateException("pool not replaced");
            emit("RECOVERY",key,old,fresh);
        }
    }
    static void quant(String line)throws Exception{
        String[] a=line.split("\\t",-1);
        String key=a[0],s=a[1],id=a[2],mode=a[3];Instant input=Instant.parse(a[4]);
        boolean truncate=mode.equals("QUANT_TRUNC");
        var props=Evidence.props("K3");
        if(truncate)props.setProperty("sessionVariables","sql_mode='ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,TIME_TRUNCATE_FRACTIONAL'");
        try(Connection c=DriverManager.getConnection(Evidence.URL,props)){
            c.setAutoCommit(false);String wid=state(c,key,"W",true)[0];
            var ci=c.unwrap(com.mysql.cj.jdbc.ConnectionImpl.class);
            String cached=ci.getSession().getServerSession().getServerVariable("sql_mode");
            emit("QUANT_MODE",key,mode,cached,input.toString());
            String api;
            try(var p=c.prepareStatement("INSERT INTO exp10_quant_"+s+"(id,v) VALUES (?,?)")){
                p.setString(1,id);
                switch(s){
                    case "ts" -> {p.setTimestamp(2,Timestamp.from(input));api="setTimestamp";}
                    case "dt" -> {p.setObject(2,LocalDateTime.ofInstant(input,ZoneOffset.UTC));api="setObject";}
                    case "us" -> {long v=Handlers.encode(input,1000000);
                        if(!truncate&&input.getNano()%1000>=500)v=Math.addExact(v,1);p.setLong(2,v);api="setLong";}
                    default -> throw new IllegalArgumentException(s);
                }
                var ps=p.unwrap(com.mysql.cj.jdbc.ClientPreparedStatement.class);
                String binding=ps.getQueryBindings().getBindValues()[1].getMysqlType().name();
                int count=p.executeUpdate();
                if(count!=1||p.getWarnings()!=null)throw new SQLException("quant write count/warning");
                emit("QUANT_BIND",key,api,binding,ps.getClass().getName(),Integer.toString(count));
            }
            c.commit();emit("TX",key,"COMMIT",wid);
            try(Connection r=DriverManager.getConnection(Evidence.URL,Evidence.props("K3"))){
                String rid=state(r,key,"J",true)[0];if(rid.equals(wid))throw new IllegalStateException("quant reader reused");
                try(var p=r.prepareStatement("SELECT v FROM exp10_quant_"+s+" WHERE id=?")){
                    p.setString(1,id);try(var rs=p.executeQuery()){
                        if(!rs.next())throw new SQLException("missing quant value");
                        Instant v=readInstant(rs,"v",s);if(rs.next())throw new SQLException("extra quant row");
                        emit("QUANT",key,v.toString());
                    }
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
            for(String line:lines){
                String[] parts=line.split("\\t",-1);
                if(parts[3].startsWith("QUANT_"))quant(line);
                else{
                    if(parts[3].equals("RECOVER"))pollution(context.getBean(HikariDataSource.class),parts[0],parts[2]);
                    if(config.equals("BAD"))badProtection(context.getBean(HikariDataSource.class),parts[0],parts[2]);
                    execute(f,line);
                }
            }
            emit("END",String.valueOf(lines.size()));
        }
    }
}
