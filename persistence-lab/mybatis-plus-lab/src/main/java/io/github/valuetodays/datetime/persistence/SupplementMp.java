package io.github.valuetodays.datetime.persistence;

import com.baomidou.mybatisplus.autoconfigure.ConfigurationCustomizer;
import com.baomidou.mybatisplus.core.handlers.MetaObjectHandler;
import com.zaxxer.hikari.*;
import org.apache.ibatis.reflection.MetaObject;
import org.apache.ibatis.session.*;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.*;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.context.annotation.Bean;
import javax.sql.DataSource;
import java.time.*;
import java.sql.*;
import java.util.Map;

@SpringBootConfiguration
@EnableAutoConfiguration
@MapperScan(basePackageClasses=SupplementEpochMapper.class,annotationClass=org.apache.ibatis.annotations.Mapper.class)
public class SupplementMp {
    static final Instant T=Instant.parse("2026-12-31T17:30:00Z"),U=T.plusSeconds(60);
    private static boolean global;
    @Bean(destroyMethod="close") public HikariDataSource pool(){
        HikariConfig c=new HikariConfig();c.setJdbcUrl(Evidence.URL);c.setDataSourceProperties(Evidence.props("K3"));c.setMaximumPoolSize(1);c.setMinimumIdle(1);return new HikariDataSource(c);
    }
    @Bean @org.springframework.context.annotation.Primary public DataSource dataSource(HikariDataSource p){return Trace.dataSource(p);}
    @Bean public ConfigurationCustomizer handler(){return c->{if(global)c.getTypeHandlerRegistry().register(Instant.class,new Handlers.EpochMillis());};}
    @Bean public MetaObjectHandler fill(){return new MetaObjectHandler(){
        @Override public void insertFill(MetaObject m){
            if(!(m.getOriginalObject() instanceof SupplementFill))return;
            Evidence.emit("SUP_FILL","before",Evidence.norm(m.getValue("createdAt")),Evidence.norm(m.getValue("createdLocal")));
            strictInsertFill(m,"createdAt",Instant.class,T);
            strictInsertFill(m,"createdLocal",LocalDateTime.class,LocalDateTime.ofInstant(T,ZoneId.of("Asia/Shanghai")));
            Evidence.emit("SUP_FILL","after",Evidence.norm(m.getValue("createdAt")),Evidence.norm(m.getValue("createdLocal")));
        }
        @Override public void updateFill(MetaObject m){}
    };}
    private static void count(int n){if(n!=1)throw new IllegalStateException("row count "+n);}
    private static void step(String key,Runnable r){Trace.begin(key);try{r.run();}finally{Trace.end();}}
    private static void epoch(SqlSession s,String p){
        SupplementEpochMapper m=s.getMapper(SupplementEpochMapper.class);SupplementEpoch x=new SupplementEpoch();x.setId(p+"-global");x.setV(T);
        var ms=s.getConfiguration().getMappedStatement(SupplementEpochMapper.class.getName()+".insert");
        String h=ms.getBoundSql(x).getParameterMappings().stream().filter(v->v.getProperty().endsWith("v")).findFirst().orElseThrow().getTypeHandler().getClass().getName();
        Evidence.emit("SUP_GLOBAL_HANDLER",h,s.getConfiguration().getTypeHandlerRegistry().getTypeHandler(Instant.class).getClass().getName());
        step("global-W",()->count(m.insert(x)));
        step("global-R",()->{SupplementEpoch v=m.selectById(x.getId());Evidence.emit("SUP_GLOBAL_VALUE",v.getId(),Evidence.norm(v.getV()));});
        step("global-seed",()->{SupplementEpoch v=m.selectById(p+"-seed");Evidence.emit("SUP_GLOBAL_VALUE",v.getId(),Evidence.norm(v.getV()));});
    }
    private static void audit(SqlSession s,String p)throws Exception{
        Connection c=s.getConnection();
        try(Statement st=c.createStatement()){st.execute("SET TIMESTAMP="+U.getEpochSecond());}
        try{
            try(Statement st=c.createStatement();ResultSet r=st.executeQuery("SELECT UNIX_TIMESTAMP()")){if(!r.next())throw new SQLException("clock");Evidence.emit("SUP_DB_CLOCK",r.getString(1));}
            SupplementDefaultMapper d=s.getMapper(SupplementDefaultMapper.class);SupplementFillMapper f=s.getMapper(SupplementFillMapper.class);
            SupplementDefault a=new SupplementDefault();a.setId(p+"-omit");step("omit-W",()->count(d.insert(a)));
            SupplementFill b=new SupplementFill();b.setId(p+"-fill");step("fill-W",()->count(f.insert(b)));
            step("null-W",()->count(d.explicitNull(p+"-null")));
            for(String x:new String[]{"omit","fill","null"})step(x+"-R",()->{SupplementDefault v=d.selectById(p+"-"+x);Evidence.emit("SUP_DEFAULT_VALUE",v.getId(),Evidence.norm(v.getCreatedAt()),Evidence.norm(v.getCreatedLocal()));});
        }finally{try(Statement st=c.createStatement()){st.execute("SET TIMESTAMP=0");}}
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=2||!args[1].matches("[a-z0-9-]+")||!java.util.Set.of("epoch","audit").contains(args[0]))throw new IllegalArgumentException("mode prefix");
        global=args[0].equals("epoch");SupplementNative.env();
        SpringApplication app=new SpringApplication(SupplementMp.class);app.setWebApplicationType(WebApplicationType.NONE);
        app.setDefaultProperties(Map.of("spring.main.banner-mode","off","logging.level.root","ERROR","mybatis-plus.global-config.banner","false","mybatis-plus.mapper-locations","classpath*:/mapper/**/*.xml","mybatis-plus.configuration.cache-enabled","false","mybatis-plus.configuration.local-cache-scope","STATEMENT"));
        try(var context=app.run();SqlSession s=context.getBean(SqlSessionFactory.class).openSession(true)){
            Evidence.emit("SUP_STATE",args[0],String.join("|",Evidence.state(s.getConnection())));
            if(global)epoch(s,args[1]);else audit(s,args[1]);
            Evidence.emit("SUP_END_STATE",args[0],String.join("|",Evidence.state(s.getConnection())));
        }
        Evidence.emit("SUP_END",args[0]);
    }
}
