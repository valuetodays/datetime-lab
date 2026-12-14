package io.github.valuetodays.datetime.orderintegration;

import com.baomidou.mybatisplus.core.MybatisConfiguration;
import com.baomidou.mybatisplus.core.MybatisSqlSessionFactoryBuilder;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import io.github.valuetodays.datetime.lab.business.OrderTimeService;
import io.github.valuetodays.datetime.orderapi.Exp12Evidence;
import io.github.valuetodays.datetime.orderapi.Exp12MappingEvidence;
import io.github.valuetodays.datetime.orderapi.Exp12OrderRow;
import io.github.valuetodays.datetime.ordercross.Exp13SessionGuard;
import io.github.valuetodays.datetime.ordercross.Exp13TraceDataSource;
import io.github.valuetodays.datetime.orderquery.QueryBounds;
import io.github.valuetodays.datetime.orderquery.QueryRequest;
import io.github.valuetodays.datetime.persistence.Evidence;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.LocalCacheScope;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;
import javax.sql.DataSource;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.*;
import java.util.*;

/** Independent EXP-14 read-only JVM. Uses actual EXP-12 rows, never a report seed. */
public final class Exp14ReaderMain {
    static final String NS = "io.github.valuetodays.datetime.orderintegration.Exp14QueryMapper.";
    static final String XML = "exp14/Exp14QueryMapper.xml";
    static final ZoneId BUSINESS_ZONE = ZoneId.of("Asia/Shanghai");
    private static final String NIL = "<NULL>";
    private static final Map<String,String> STORAGE = Map.of("ts","Ts","dt","Dt","us","Us");
    private static final Set<String> FIELDS = Set.of("created","paid","expired","settlement");
    private static final Set<String> GLOBALS = Set.of("+00:00","+08:00","-05:00");
    private static final Set<String> ZONES = Set.of("UTC","Asia/Shanghai","America/New_York","Europe/London","Asia/Kolkata");
    private Exp14ReaderMain() {}

    static MybatisConfiguration configuration(DataSource ds) throws Exception {
        var c = new MybatisConfiguration();
        if (ds != null) c.setEnvironment(new Environment("exp14-reader", new JdbcTransactionFactory(), ds));
        c.setCacheEnabled(false);
        c.setLocalCacheScope(LocalCacheScope.STATEMENT);
        c.addInterceptor(new Exp12MappingEvidence());
        for (String resource : List.of("mapper/exp12/Exp12OrderMapper.xml", XML)) {
            try (var in = Exp14ReaderMain.class.getClassLoader().getResourceAsStream(resource)) {
                if (in == null) throw new IllegalStateException("missing mapper " + resource);
                new XMLMapperBuilder(in,c,resource,c.getSqlFragments()).parse();
            }
        }
        return c;
    }

    static String suffix(String storage) {
        String value = STORAGE.get(storage);
        if (value == null) throw new IllegalArgumentException("EXP14_STORAGE");
        return value;
    }

    static String statement(String op,String storage,String field) {
        if (!Set.of("ids","count").contains(op) || !FIELDS.contains(field) && !field.equals("between"))
            throw new IllegalArgumentException("EXP14_QUERY");
        return NS+op+suffix(storage)+Character.toUpperCase(field.charAt(0))+field.substring(1);
    }

    static String pattern(String scope,String storage) {
        suffix(storage);
        if (scope == null || scope.length()>110 || !scope.matches("EXP14-[A-Za-z0-9-]+-")
                || !scope.endsWith("-"+storage+"-"))
            throw new IllegalArgumentException("EXP14_SCOPE");
        return scope+"%";
    }

    static QueryRequest range(String scope,String storage,String field,String start,String end) {
        if (!FIELDS.contains(field)) throw new IllegalArgumentException("EXP14_FIELD");
        var p=pattern(scope,storage);
        // Query the entire cohort; a wrong business zone must not silently hide a row.
        return field.equals("settlement") ? QueryRequest.dates(p,null,LocalDate.parse(start),LocalDate.parse(end))
                : QueryRequest.events(p,null,Instant.parse(start),Instant.parse(end));
    }

    static QueryRequest period(String scope,String storage,String field,String kind,String label,ZoneId zone) {
        if (!FIELDS.contains(field)) throw new IllegalArgumentException("EXP14_FIELD");
        var p=pattern(scope,storage);
        if (field.equals("settlement")) {
            var dates=QueryBounds.dates(kind,label);
            return QueryRequest.dates(p,null,dates.start(),dates.end());
        }
        var r=QueryBounds.period(kind,label,zone);
        return QueryRequest.events(p,null,r.startInclusive(),r.endExclusive());
    }

    // Wire: case<TAB>operation<TAB>storage<TAB>scope<TAB>arguments...
    record Input(String key,String op,String storage,String scope,List<String> args) {
        static Input parse(String line) {
            var a=line.split("\t",-1);
            if(a.length<4 || !a[0].matches("[A-Za-z0-9_./-]+")) throw new IllegalArgumentException("EXP14_WIRE");
            pattern(a[3],a[2]);
            int n=switch(a[1]) {
                case "snapshot" -> 3;                 // three explicit as-of Instants
                case "range" -> 3;                    // field/start/end
                case "period" -> 3;                   // field/kind/label, Shanghai
                case "wrong-default-day" -> 1;        // actual paid physical ID
                case "wrong-utc-day" -> 2;            // event field / date
                case "wrong-between" -> 2;            // start/end
                default -> throw new IllegalArgumentException("EXP14_OPERATION");
            };
            if(a.length!=4+n || Arrays.stream(a).anyMatch(String::isEmpty))
                throw new IllegalArgumentException("EXP14_WIRE_FIELDS");
            return new Input(a[0],a[1],a[2],a[3],List.of(Arrays.copyOfRange(a,4,a.length)));
        }
    }

    static void emit(String kind,String... fields) {
        Exp12Evidence.emit("EXP14_"+kind,fields);
    }

    private static String value(Object o) { return o==null?NIL:o.toString(); }

    private static List<Exp12OrderRow> rows(SqlSession session,Input in) {
        return session.selectList(NS+"rows"+suffix(in.storage()),Map.of("pattern",pattern(in.scope(),in.storage())));
    }

    private static void snapshot(SqlSession session,Input in) {
        List<Instant> times=in.args().stream().map(Instant::parse).toList();
        for(var t:times) QueryBounds.validate(t,t);
        List<Exp12OrderRow> rows=rows(session,in);
        var service=new OrderTimeService(Clock.fixed(Instant.EPOCH,ZoneOffset.UTC),BUSINESS_ZONE,Duration.ofMinutes(30));
        for(var row:rows) {
            var order=row.order(); // domain reconstructed from real SQL, including its persisted zone
            var calculated=service.settlementDate(order).orElse(null);
            emit("ROW",row.id,value(row.created),value(row.expired),value(row.paid),value(row.settlement),row.zone,value(calculated));
            for(var t:times) emit("EXPIRY",row.id,t.toString(),Boolean.toString(service.isExpired(order,t)));
        }
        emit("ROW_DONE",Integer.toString(rows.size()));
    }

    private static void query(SqlSession session,Input in,String field,QueryRequest p,String kind,String label,String zone) {
        // Preserve actual ordered members including duplicates; COUNT is a second actual SQL.
        List<String> ids=session.selectList(statement("ids",in.storage(),field),p);
        Long count=session.selectOne(statement("count",in.storage(),field),p);
        emit("RANGE",in.op(),in.storage(),field,in.scope(),kind,label,zone,p.start.toString(),p.end.toString());
        emit("COUNT",Long.toString(Objects.requireNonNull(count)));
        for(String id:ids) emit("MEMBER",id);
        emit("QUERY_DONE",Integer.toString(ids.size()));
    }

    static void execute(SqlSession session,Input in) {
        var a=in.args(); var s=in.scope(); var st=in.storage();
        switch(in.op()) {
            case "snapshot" -> snapshot(session,in);
            case "range" -> query(session,in,a.get(0),range(s,st,a.get(0),a.get(1),a.get(2)),"explicit","-", "-");
            case "period" -> query(session,in,a.get(0),period(s,st,a.get(0),a.get(1),a.get(2),BUSINESS_ZONE),a.get(1),a.get(2),a.get(0).equals("settlement")?"DATE":BUSINESS_ZONE.getId());
            case "wrong-default-day" -> {
                if (!a.get(0).equals(s+"O02")) throw new IllegalArgumentException("EXP14_NEG01_ID");
                var row=rows(session,in).stream().filter(r->r.id.equals(a.get(0))).findFirst().orElseThrow();
                LocalDate wrong=Objects.requireNonNull(row.paid).atZone(ZoneId.systemDefault()).toLocalDate();
                emit("NEG_DEFAULT",row.id,row.paid.toString(),ZoneId.systemDefault().getId(),wrong.toString());
                query(session,in,"paid",period(s,st,"paid","day",wrong.toString(),BUSINESS_ZONE),"day",wrong.toString(),BUSINESS_ZONE.getId());
            }
            case "wrong-utc-day" -> {
                if(a.get(0).equals("settlement")) throw new IllegalArgumentException("EXP14_NEG03_FIELD");
                query(session,in,a.get(0),period(s,st,a.get(0),"day",a.get(1),ZoneOffset.UTC),"day",a.get(1),"UTC");
            }
            case "wrong-between" -> query(session,in,"between",range(s,st,"paid",a.get(0),a.get(1)),"explicit","-","-");
            default -> throw new IllegalArgumentException("EXP14_OPERATION");
        }
    }

    public static void main(String[] args) throws Exception {
        if(args.length!=3 || !ZONES.contains(args[0]) || !GLOBALS.contains(args[1]))
            throw new IllegalArgumentException("usage: Exp14ReaderMain expectedJvmZone expectedGlobal actions.tsv");
        // Validate the whole batch before opening a DB connection.
        var actions=Files.readAllLines(Path.of(args[2]),StandardCharsets.UTF_8).stream().map(Input::parse).toList();
        var keys=new HashSet<String>();
        if(actions.isEmpty() || actions.stream().anyMatch(x->!keys.add(x.key()))) throw new IllegalArgumentException("EXP14_EMPTY_OR_DUPLICATE_ACTION");
        Exp12Evidence.environment(args[1],args[0]);
        var config=new HikariConfig();
        config.setJdbcUrl(Evidence.URL);
        config.setDataSourceProperties(Evidence.props("K3"));
        config.setAutoCommit(false);
        config.setMaximumPoolSize(1);
        config.setMinimumIdle(0);
        config.setIdleTimeout(0);
        config.setMaxLifetime(0);
        config.setKeepaliveTime(0);
        config.setPoolName("exp14-reader");
        try(var pool=new HikariDataSource(config)) {
            try(var connection=pool.getConnection()) {
                var state=Exp13SessionGuard.inspect(connection);
                if(!args[1].equals(state[2]) || !"UTC".equals(state[4])) throw new IllegalStateException("EXP14_INITIAL_ENV");
                emit("BOOT",Long.toString(ProcessHandle.current().pid()),String.join("|",state));
                connection.rollback();
            }
            var factory=new MybatisSqlSessionFactoryBuilder().build(configuration(Exp13TraceDataSource.wrap(pool)));
            for(var in:actions) {
                Exp12Evidence.begin(in.key());
                var startedAt=Instant.now();
                long startedNs=System.nanoTime();
                boolean succeeded=false;
                try(var session=factory.openSession(false)) {
                    // guard on the actual checkout; additionally record Global as an experiment assertion.
                    var state=Evidence.state(session.getConnection());
                    if(!args[1].equals(state[2]) || !"UTC".equals(state[4])) throw new IllegalStateException("EXP14_ACTUAL_ENV");
                    emit("ACTION",in.op(),in.storage(),in.scope(),String.join("|",state));
                    execute(session,in);
                    session.rollback(true); // explicitly close the read-only transaction
                    succeeded=true;
                } catch(Exception failure) {
                    succeeded=false;
                    emit("ACTION_ERROR",Evidence.diagnostics(failure));
                    throw failure;
                } finally {
                    emit("ACTION_TIMING",in.storage(),startedAt.toString(),Instant.now().toString(),
                            Long.toString(System.nanoTime()-startedNs),succeeded?"SUCCESS":"FAIL");
                    if(succeeded) emit("ACTION_DONE");
                    Exp12Evidence.end();
                }
            }
            emit("END",Integer.toString(actions.size()));
        }
    }
}
