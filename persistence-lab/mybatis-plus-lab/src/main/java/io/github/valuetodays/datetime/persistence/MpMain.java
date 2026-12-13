package io.github.valuetodays.datetime.persistence;

import com.zaxxer.hikari.*;
import org.apache.ibatis.session.*;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.*;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.context.annotation.Bean;
import javax.sql.DataSource;
import java.util.Map;

@SpringBootConfiguration
@EnableAutoConfiguration
@MapperScan(basePackageClasses=TimeMapper.class,annotationClass=org.apache.ibatis.annotations.Mapper.class)
public class MpMain {
    private static String contract;
    @Bean(destroyMethod="close") public HikariDataSource physicalPool(){
        HikariConfig c=new HikariConfig();c.setJdbcUrl(Evidence.URL);c.setDataSourceProperties(Evidence.props(contract));
        c.setMaximumPoolSize(1);c.setMinimumIdle(1);c.setPoolName("exp09-mp");
        return new HikariDataSource(c);
    }
    @Bean @org.springframework.context.annotation.Primary public DataSource dataSource(HikariDataSource p){return Trace.dataSource(p);}
    @Bean public AuditFill auditFill(){return new AuditFill();}
    public static void main(String[] args)throws Exception{
        if(args.length!=2 && args.length!=4)throw new IllegalArgumentException("usage: CONTRACT INPUT_TSV | CONTRACT app|db PREFIX SESSION");
        contract=args[0];SpringApplication app=new SpringApplication(MpMain.class);app.setWebApplicationType(WebApplicationType.NONE);
        app.setDefaultProperties(Map.of("spring.main.banner-mode","off","logging.level.root","ERROR",
            "mybatis-plus.global-config.banner","false","mybatis-plus.mapper-locations","classpath*:/mapper/**/*.xml","mybatis-plus.configuration.cache-enabled","false",
            "mybatis-plus.configuration.local-cache-scope","STATEMENT"));
        try(var context=app.run()){
            var f=context.getBean(SqlSessionFactory.class);
            if(args.length==4){
                if(args[1].equals("special"))SpecialMain.run(f,args[2]);
                else AuditMain.run(f,context.getBean(AuditFill.class),args[1],args[2],args[3]);return;
            }
            NativeMain.run(f,new NativeMain.Store(){
                public void write(SqlSession s,Paths p,String id,Object v){
                    if(s.getMapper(TimeMapper.class).insert(TimeEntity.of(id,p,v))!=1)throw new IllegalStateException("insert count");
                }
                public Object read(SqlSession s,Paths p,String id){
                    TimeEntity e=s.getMapper(TimeMapper.class).selectById(id);return e==null?null:e.value(p);
                }
                public String handler(SqlSession s,Paths p,String op,String id,Object v){
                    var m=s.getConfiguration().getMappedStatement(TimeMapper.class.getName()+"."+(op.equals("W")?"insert":"selectById"));
                    String prop=TimeEntity.property(p);
                    if(op.equals("W"))return m.getBoundSql(TimeEntity.of(id,p,v)).getParameterMappings().stream()
                        .filter(x->x.getProperty().equals(prop)||x.getProperty().endsWith("."+prop)).findFirst().orElseThrow().getTypeHandler().getClass().getName();
                    return m.getResultMaps().getFirst().getResultMappings().stream().filter(x->prop.equals(x.getProperty()))
                        .findFirst().orElseThrow().getTypeHandler().getClass().getName();
                }
            },args);
        }
    }
}
