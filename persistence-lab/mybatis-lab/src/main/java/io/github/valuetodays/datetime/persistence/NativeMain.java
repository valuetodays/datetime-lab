package io.github.valuetodays.datetime.persistence;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.sql.*;
import java.time.*;
import java.time.zone.ZoneRulesProvider;
import java.util.*;
import javax.sql.DataSource;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.*;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class NativeMain {
    public static final class Value {
        private Object value;
        public Object getValue(){return value;}
        public void setValue(Object value){this.value=value;}
    }
    public static SqlSessionFactory factory(DataSource ds){
        Configuration c=new Configuration(new Environment("exp09",new JdbcTransactionFactory(),ds));
        c.setCacheEnabled(false);c.setLocalCacheScope(LocalCacheScope.STATEMENT);
        c.setMapUnderscoreToCamelCase(true);
        StringBuilder x=new StringBuilder("<?xml version=\"1.0\" encoding=\"UTF-8\"?><!DOCTYPE mapper PUBLIC \"-//mybatis.org//DTD Mapper 3.0//EN\" \"https://mybatis.org/dtd/mybatis-3-mapper.dtd\"><mapper namespace=\"exp09\">");
        for(Paths p:Paths.values()){
            String type=p.type.getName(),h=p.handler==null?"":" typeHandler=\""+p.handler.getName()+"\"";
            x.append("<resultMap id=\"m").append(p.name()).append("\" type=\"").append(Value.class.getName()).append("\"><result property=\"value\" column=\"v\" javaType=\"").append(type).append("\"").append(h).append("/></resultMap>");
        }
        for(Paths p:Paths.values()){
            String type=p.type.getName(),h=p.handler==null?"":",typeHandler="+p.handler.getName();
            x.append("<insert id=\"w").append(p.name()).append("\">INSERT INTO exp09_core(id,").append(p.column)
                .append(") VALUES (#{id,javaType=java.lang.String},#{value,javaType=").append(type).append(h).append("})</insert>");
            x.append("<select id=\"r").append(p.name()).append("\" resultMap=\"m").append(p.name()).append("\">SELECT ").append(p.column)
                .append(" AS v FROM exp09_core WHERE id=#{id,javaType=java.lang.String}</select>");
        }
        x.append("</mapper>");
        try(InputStream in=new ByteArrayInputStream(x.toString().getBytes(StandardCharsets.UTF_8))){
            new XMLMapperBuilder(in,c,"exp09-generated.xml",c.getSqlFragments()).parse();
        }catch(IOException ex){throw new UncheckedIOException(ex);}
        return new SqlSessionFactoryBuilder().build(c);
    }
    public interface Store {
        void write(SqlSession s,Paths p,String id,Object v);
        Object read(SqlSession s,Paths p,String id);
        String handler(SqlSession s,Paths p,String op,String id,Object value);
    }
    static final Store NATIVE=new Store(){
        public void write(SqlSession s,Paths p,String id,Object v){if(s.insert("exp09.w"+p.name(),Map.of("id",id,"value",v))!=1)throw new IllegalStateException("insert count");}
        public Object read(SqlSession s,Paths p,String id){Value v=s.selectOne("exp09.r"+p.name(),Map.of("id",id));return v==null?null:v.getValue();}
        public String handler(SqlSession s,Paths p,String op,String id,Object v){
            var m=s.getConfiguration().getMappedStatement("exp09."+(op.equals("W")?"w":"r")+p.name());
            if(op.equals("W"))return m.getBoundSql(Map.of("id",id,"value",v)).getParameterMappings().get(1).getTypeHandler().getClass().getName();
            return m.getResultMaps().getFirst().getResultMappings().getFirst().getTypeHandler().getClass().getName();
        }
    };
    public static void run(SqlSessionFactory f,Store store,String[] args)throws Exception{
        if(args.length!=2)throw new IllegalArgumentException("usage: CONTRACT INPUT_TSV");
        var lines=Files.readAllLines(Path.of(args[1]),StandardCharsets.UTF_8);
        Evidence.emit("ENV",ZoneId.systemDefault().getId(),System.getProperty("java.runtime.version"),System.getProperty("java.vendor"),ZoneRulesProvider.getVersions("America/New_York").lastKey());
        try(SqlSession session=f.openSession(true)){
            var c=session.getConnection();Evidence.emit("STATE",Evidence.state(c));
            Set<String> keys=new HashSet<>();
            for(String line:lines){
                String[] a=line.split("\t",-1);if(a.length!=5||!keys.add(a[0])||!a[2].matches("[A-Za-z0-9_-]+"))throw new IllegalArgumentException("bad input");
                String key=a[0],op=a[1],id=a[2];Paths p=Paths.valueOf(a[3]);Object value=p.input(a[4]);
                if(!Set.of("W","R").contains(op))throw new IllegalArgumentException("bad op");
                String handler=store.handler(session,p,op,id,value);
                Trace.begin(key);
                try{
                    Object result=null;
                    if(op.equals("W"))store.write(session,p,id,value);else result=store.read(session,p,id);
                    Evidence.emit("CASE",key,op,id,p.name(),Evidence.cls(value),Evidence.norm(value),handler,"OK",Evidence.cls(result),Evidence.norm(result),Evidence.raw(result));
                }catch(Exception e){
                    Evidence.emit("CASE",key,op,id,p.name(),Evidence.cls(value),Evidence.norm(value),handler,"ERROR",Evidence.cls(e),Evidence.diagnostics(e),"-");
                    session.rollback(true);
                }finally{Trace.end();session.clearCache();}
            }
            Evidence.emit("END_STATE",Evidence.state(c));
            Evidence.emit("END",String.valueOf(keys.size()));
        }
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=2)throw new IllegalArgumentException("usage: CONTRACT INPUT_TSV");
        UnpooledDataSource ds=new UnpooledDataSource("com.mysql.cj.jdbc.Driver",Evidence.URL,Evidence.props(args[0]));
        run(factory(Trace.dataSource(ds)),NATIVE,args);
    }
}
