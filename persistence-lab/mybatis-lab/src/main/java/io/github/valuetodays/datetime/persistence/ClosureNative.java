package io.github.valuetodays.datetime.persistence;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.sql.*;
import java.time.*;
import java.util.*;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.*;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;
import org.apache.ibatis.type.JdbcType;

/** R02/R03/R04, actual JDBC methods and session-local server prepare counters. */
public final class ClosureNative {
    private static final Instant T=Instant.parse("2026-12-31T17:30:00Z");
    private record Path(String key,String col,String javaType,String jdbcType) {}
    private static final List<Path> PATHS=List.of(
        new Path("date","day","java.util.Date","DATE"),new Path("time","tm","java.util.Date","TIME"),
        new Path("hint","ts","java.time.Instant","DATE"),new Path("exact","ts","java.time.Instant","TIMESTAMP"));
    private static SqlSessionFactory factory(boolean server){
        Properties p=Evidence.props("K3");
        p.setProperty("useServerPrepStmts",Boolean.toString(server));p.setProperty("cachePrepStmts","false");
        p.setProperty("emulateUnsupportedPstmts","false");
        var ds=new UnpooledDataSource("com.mysql.cj.jdbc.Driver",Evidence.URL,p);
        Configuration c=new Configuration(new Environment("closure",new JdbcTransactionFactory(),Trace.dataSource(ds)));
        c.setCacheEnabled(false);c.setLocalCacheScope(LocalCacheScope.STATEMENT);
        c.getTypeHandlerRegistry().register(Instant.class,JdbcType.TIMESTAMP,new Handlers.CalendarInstant());
        StringBuilder xml=new StringBuilder("<?xml version=\"1.0\" encoding=\"UTF-8\"?><!DOCTYPE mapper PUBLIC \"-//mybatis.org//DTD Mapper 3.0//EN\" \"https://mybatis.org/dtd/mybatis-3-mapper.dtd\"><mapper namespace=\"closure\">");
        for(Path x:PATHS)xml.append("<resultMap id=\"m").append(x.key()).append("\" type=\"").append(NativeMain.Value.class.getName())
            .append("\"><result property=\"value\" column=\"v\" javaType=\"").append(x.javaType()).append("\" jdbcType=\"").append(x.jdbcType()).append("\"/></resultMap>");
        for(Path x:PATHS){
            xml.append("<insert id=\"w").append(x.key()).append("\">INSERT INTO exp09_final_native(id,").append(x.col()).append(") VALUES(#{id,javaType=java.lang.String},#{value,javaType=").append(x.javaType()).append(",jdbcType=").append(x.jdbcType()).append("})</insert>");
            xml.append("<select id=\"r").append(x.key()).append("\" resultMap=\"m").append(x.key()).append("\">SELECT ").append(x.col()).append(" AS v FROM exp09_final_native WHERE id=#{id,javaType=java.lang.String}</select>");
        }
        xml.append("</mapper>");
        try(var in=new ByteArrayInputStream(xml.toString().getBytes(StandardCharsets.UTF_8))){new XMLMapperBuilder(in,c,"closure-native.xml",c.getSqlFragments()).parse();}
        catch(IOException e){throw new UncheckedIOException(e);}
        return new SqlSessionFactoryBuilder().build(c);
    }
    private static void counters(Connection c,String key,String stage)throws SQLException{
        Map<String,String> values=new HashMap<>();
        try(Statement s=c.createStatement();ResultSet r=s.executeQuery("SHOW SESSION STATUS WHERE Variable_name IN ('Com_stmt_prepare','Com_stmt_execute','Com_stmt_close')")){
            while(r.next())if(values.put(r.getString(1).toLowerCase(Locale.ROOT),r.getString(2))!=null)throw new SQLException("duplicate counter");
        }
        if(values.size()!=3)throw new SQLException("missing session counters");
        Evidence.emit("FINAL_COUNTER",key,stage,values.get("com_stmt_prepare"),values.get("com_stmt_execute"),values.get("com_stmt_close"));
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=1||!Set.of("client","server").contains(args[0]))throw new IllegalArgumentException("protocol");
        String protocol=args[0];SupplementNative.env();
        SqlSessionFactory f=factory(protocol.equals("server"));
        try(SqlSession s=f.openSession(true)){
            Connection c=s.getConnection();Evidence.emit("FINAL_STATE",protocol,String.join("|",Evidence.state(c)));
            counters(c,protocol,"before");
            for(Path x:PATHS){
                String key=protocol+"-"+x.key();
                Object v=x.javaType().equals("java.util.Date")?java.util.Date.from(T):T;
                Map<String,Object> params=Map.of("id",key,"value",v);
                String w="closure.w"+x.key(),r="closure.r"+x.key();
                var config=f.getConfiguration();
                var wh=config.getMappedStatement(w).getBoundSql(params).getParameterMappings().get(1);
                var rh=config.getMappedStatement(r).getResultMaps().getFirst().getResultMappings().getFirst();
                Evidence.emit("FINAL_MAPPING",key,wh.getJdbcType().name(),wh.getTypeHandler().getClass().getName(),rh.getJdbcType().name(),rh.getTypeHandler().getClass().getName());
                Trace.begin(key+"-W");try{if(s.insert(w,params)!=1)throw new SQLException("insert count");}finally{Trace.end();}
                Object value;Trace.begin(key+"-R");try{NativeMain.Value row=s.selectOne(r,params);if(row==null)throw new SQLException("missing row");value=row.getValue();}finally{Trace.end();}
                Evidence.emit("FINAL_VALUE",key,Evidence.cls(value),Evidence.norm(value));
            }
            counters(c,protocol,"after");
            Evidence.emit("FINAL_END_STATE",protocol,String.join("|",Evidence.state(c)));
        }
        Evidence.emit("FINAL_END",protocol);
    }
}
