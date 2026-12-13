package io.github.valuetodays.datetime.orderquery;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import com.mysql.cj.jdbc.ClientPreparedStatement;
import io.github.valuetodays.datetime.order.MappingEvidence;
import io.github.valuetodays.datetime.persistence.Evidence;
import io.github.valuetodays.datetime.persistence.Trace;
import org.apache.ibatis.session.*;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.*;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.*;
import javax.sql.DataSource;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.sql.*;
import java.time.*;
import java.time.zone.ZoneRulesProvider;
import java.util.*;

/** EXP-11 isolated Spring Boot/MP entry point. EXP-10 scan and XML paths are unchanged. */
@SpringBootConfiguration(proxyBeanMethods=false)
@EnableAutoConfiguration
@MapperScan(basePackageClasses=OrderQueryMapper.class)
public class OrderQueryMain {
    private static final Set<String> UTC=Set.of("UTC","GMT","Z","Etc/UTC","+00:00","GMT+00:00");
    private static final Map<String,String> FIELDS=Map.of("created","created_at","paid","paid_at","expired","expired_at","settlement","settlement_date");
    private static final Map<String,String> SUFFIX=Map.of("ts","Ts","dt","Dt","us","Us");
    private static final String NS=OrderQueryMapper.class.getName()+".";
    private static final String NIL="<NULL>";

    static void emit(String type,String... fields) {
        StringJoiner j=new StringJoiner("\t");j.add("EXP11").add(type);
        for(String s:fields)j.add(Base64.getEncoder().encodeToString(Objects.requireNonNull(s).getBytes(StandardCharsets.UTF_8)));
        System.out.println(j);
    }
    static String[] join(String[] a,String...b){
        String[] out=Arrays.copyOf(a,a.length+b.length);System.arraycopy(b,0,out,a.length,b.length);return out;
    }
    static Properties props(){
        var p=Evidence.props("K3");
        p.setProperty("user","lab_exp11");
        return p;
    }
    @Bean(destroyMethod="close") public HikariDataSource physicalPool(){
        var cfg=new HikariConfig();cfg.setJdbcUrl(Evidence.URL);cfg.setDataSourceProperties(props());
        cfg.setAutoCommit(false);cfg.setMaximumPoolSize(1);cfg.setMinimumIdle(0);cfg.setPoolName("exp11-query");
        return new HikariDataSource(cfg);
    }
    @Bean @Primary public DataSource dataSource(HikariDataSource pool){return Trace.dataSource(pool);}
    @Bean public org.apache.ibatis.plugin.Interceptor mappingEvidence(){return new MappingEvidence();}
    static String[] state(Connection c,String role)throws SQLException{
        var s=Evidence.state(c);
        emit("STATE",join(new String[]{role},s));
        if(!UTC.contains(s[3])||!UTC.contains(s[7])||!"UTC".equals(s[8])||
                !"true".equals(s[9])||!"true".equals(s[10])||
                !"false".equals(s[13])||!"true".equals(s[14])||
                !"lab_exp11@%".equals(s[6])||!"false".equals(s[15]))
            throw new IllegalStateException("SESSION_CONTRACT");
        return s;
    }
    static String column(String field){
        var col=FIELDS.get(field);if(col==null)throw new IllegalArgumentException("FIELD");return col;
    }
    static String statement(String operation,String storage,String field){
        var s=SUFFIX.get(storage);if(s==null)throw new IllegalArgumentException("STORAGE");
        column(field);
        return NS+operation+s+Character.toUpperCase(field.charAt(0))+field.substring(1);
    }
    record Input(String key,String storage,String field,String pattern,String zoneFilter,String kind,
                 String label,String zone,String frozenStart,String frozenEnd,boolean report){
        static Input parse(String line){
            var a=line.split("\t",-1);
            if(a.length!=11)throw new IllegalArgumentException("WIRE_FIELDS");
            return new Input(a[0],a[1],a[2],a[3],a[4].equals(NIL)?null:a[4],a[5],a[6],
                    a[7].equals(NIL)?null:a[7],a[8],a[9],a[10].equals("1"));
        }
        QueryRequest app(){
            if(field.equals("settlement")){
                var r=QueryBounds.dates(kind,label);
                return QueryRequest.dates(pattern,zoneFilter,r.start(),r.end());
            }
            if(kind.equals("instant"))return frozen();
            var r=QueryBounds.period(kind,label,ZoneId.of(zone));
            return QueryRequest.events(pattern,zoneFilter,r.startInclusive(),r.endExclusive());
        }
        QueryRequest frozen(){
            return field.equals("settlement")?
                    QueryRequest.dates(pattern,zoneFilter,LocalDate.parse(frozenStart),LocalDate.parse(frozenEnd)):
                    QueryRequest.events(pattern,zoneFilter,Instant.parse(frozenStart),Instant.parse(frozenEnd));
        }
    }
    static String[] interval(QueryRequest p){
        return new String[]{p.start.toString(),p.end.toString()};
    }
    static void result(String role,Input i,QueryRequest p,List<String> ids,long count){
        emit("RANGE",i.key,role,p.start.toString(),p.end.toString());
        if(i.zone!=null && p.start instanceof Instant start && p.end instanceof Instant end){
            ZoneId zone=ZoneId.of(i.zone);
            emit("ZONE",i.key,role,zone.getId(),Integer.toString(zone.getRules().getOffset(start).getTotalSeconds()),
                    Integer.toString(zone.getRules().getOffset(end).getTotalSeconds()),
                    start.atZone(zone).toLocalDateTime().toString(),end.atZone(zone).toLocalDateTime().toString());
        }
        emit("COUNT",i.key,role,Long.toString(count));
        // Each row is read from actual ResultSet/Mapper, not generated from expected IDs.
        for(String id:ids)emit("MEMBER",i.key,role,id);
        emit("DONE",i.key,role,Integer.toString(ids.size()));
    }
    record Result(List<String> ids,long count){}
    static Result app(SqlSession session,Input i){
        QueryRequest p=i.app();
        Trace.begin(i.key+"/A");
        try {
            List<String> ids=session.selectList(statement("ids",i.storage,i.field),p);
            Long count=session.selectOne(statement("count",i.storage,i.field),p);
            result("A",i,p,ids,Objects.requireNonNull(count));
            return new Result(List.copyOf(ids),count);
        }finally{Trace.end();}
    }
    static void bind(PreparedStatement p,int index,Object v,String storage,String key,String op)throws SQLException{
        String method; Object actual=v;
        if(v instanceof LocalDate d){p.setObject(index,d);method="setObject";}
        else if(v instanceof String s){p.setString(index,s);method="setString";}
        else if(v instanceof Instant t){
            switch(storage){
                case "ts" -> {Timestamp value=Timestamp.from(t);p.setTimestamp(index,value);actual=value;method="setTimestamp";}
                case "dt" -> {LocalDateTime value=LocalDateTime.ofInstant(t,ZoneOffset.UTC);p.setObject(index,value);actual=value;method="setObject";}
                case "us" -> {long value=Math.addExact(Math.multiplyExact(t.getEpochSecond(),1_000_000L),t.getNano()/1000);p.setLong(index,value);actual=value;method="setLong";}
                default -> throw new IllegalArgumentException("STORAGE");
            }
        }else throw new IllegalArgumentException("BOUND_TYPE");
        var ps=p.unwrap(ClientPreparedStatement.class);
        emit("RAW_BIND",key,op,Integer.toString(index),method,Evidence.cls(actual),Evidence.norm(actual),
                ps.getQueryBindings().getBindValues()[index-1].getMysqlType().name());
    }
    static void raw(Connection c,Input i)throws SQLException{
        // No mapper, no Handler, no application-calendar result passed to this reader.
        var p=i.frozen();var col=column(i.field);
        if(!SUFFIX.containsKey(i.storage))throw new IllegalArgumentException("STORAGE");
        String where=" FROM exp11_order_"+i.storage+" WHERE order_id LIKE ? AND "+col+" >= ? AND "+col+" < ?"+
                (p.zoneFilter==null?"":" AND business_time_zone=?");
        List<String> ids=new ArrayList<>();long count=-1;
        for(String op:List.of("ids","count")){
            String sql=(op.equals("ids")?"SELECT order_id":"SELECT COUNT(*)")+where+(op.equals("ids")?" ORDER BY order_id":"");
            emit("RAW_SQL",i.key,op,sql);
            try(var ps=c.prepareStatement(sql)){
                bind(ps,1,p.pattern,i.storage,i.key,op);bind(ps,2,p.start,i.storage,i.key,op);bind(ps,3,p.end,i.storage,i.key,op);
                if(p.zoneFilter!=null)bind(ps,4,p.zoneFilter,i.storage,i.key,op);
                try(var rs=ps.executeQuery()){
                    if(op.equals("ids"))while(rs.next())ids.add(rs.getString(1));
                    else{
                        if(!rs.next())throw new SQLException("COUNT_MISSING");
                        count=rs.getLong(1);
                        if(rs.wasNull()||rs.next())throw new SQLException("COUNT_SHAPE");
                    }
                }
                if(ps.getWarnings()!=null)throw new SQLException("QUERY_WARNING");
            }
        }
        result("J",i,p,ids,count);
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=1)throw new IllegalArgumentException("positive-slice input.tsv");
        emit("ENV",ZoneId.systemDefault().getId(),System.getProperty("java.runtime.version"),
                System.getProperty("java.vendor"),ZoneRulesProvider.getVersions("UTC").lastKey());
        SpringApplication application=new SpringApplication(OrderQueryMain.class);
        application.setWebApplicationType(WebApplicationType.NONE);
        application.setDefaultProperties(Map.of("spring.main.banner-mode","off","logging.level.root","ERROR","mybatis-plus.global-config.banner","false",
            "mybatis-plus.mapper-locations","classpath*:/exp11/*.xml","mybatis-plus.configuration.cache-enabled","false","mybatis-plus.configuration.local-cache-scope","STATEMENT"));
        try(var context=application.run();
            var session=context.getBean(SqlSessionFactory.class).openSession(false);
            var raw=DriverManager.getConnection(Evidence.URL,props())){
            raw.setAutoCommit(false);
            var a=state(session.getConnection(),"A");var j=state(raw,"J");
            if(a[0].equals(j[0]))throw new IllegalStateException("READER_ID");
            int n=0;
            Map<String,Result> actual=new HashMap<>();List<Input> reports=new ArrayList<>();
            try(var lines=Files.lines(Path.of(args[0]),StandardCharsets.UTF_8)){
                for(var it=lines.iterator();it.hasNext();){
                    var q=Input.parse(it.next());
                    if(actual.put(q.key,app(session,q))!=null)throw new IllegalStateException("DUPLICATE_QUERY");
                    if(q.report)reports.add(q);
                    raw(raw,q);n++;
                }
            }
            for(Input q:reports)QueryReport.emit(q,actual);
            session.rollback(true);raw.rollback();
            emit("END",Integer.toString(n),a[0],j[0]);
        }
    }
}
