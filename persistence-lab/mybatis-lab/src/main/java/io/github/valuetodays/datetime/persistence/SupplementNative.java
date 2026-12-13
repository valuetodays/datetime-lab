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
import org.apache.ibatis.type.*;

public final class SupplementNative {
    @MappedTypes(Instant.class) @MappedJdbcTypes(value=JdbcType.BIGINT,includeNullJdbcType=false)
    public static class OnlyBigint extends Handlers.Epoch { @Override long units(){return 1000;} }
    @MappedTypes(Instant.class) @MappedJdbcTypes(value=JdbcType.BIGINT,includeNullJdbcType=true)
    public static class Both extends Handlers.Epoch { @Override long units(){return 1000;} }
    public static class DateBean {
        private java.util.Date v; public java.util.Date getV(){return v;} public void setV(java.util.Date x){v=x;}
    }
    static void env(){Evidence.emit("SUP_ENV",ZoneId.systemDefault().getId(),System.getProperty("java.runtime.version"),System.getProperty("java.vendor"),java.time.zone.ZoneRulesProvider.getVersions("America/New_York").lastKey());}
    private static SqlSessionFactory registryFactory(){
        var d=new UnpooledDataSource("com.mysql.cj.jdbc.Driver",Evidence.URL,Evidence.props("K3"));
        Configuration c=new Configuration(new Environment("supp",new JdbcTransactionFactory(),Trace.dataSource(d)));
        c.setCacheEnabled(false);c.setLocalCacheScope(LocalCacheScope.STATEMENT);
        String xml="""
        <?xml version="1.0" encoding="UTF-8"?>
        <!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN" "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
        <mapper namespace="supp">
        <resultMap id="explicit" type="io.github.valuetodays.datetime.persistence.SupplementNative$DateBean"><result property="v" column="v" javaType="java.util.Date"/></resultMap>
        <select id="auto" resultType="io.github.valuetodays.datetime.persistence.SupplementNative$DateBean">SELECT day AS v FROM exp09_s_date WHERE id='seed'</select>
        <select id="explicitRead" resultMap="explicit">SELECT day AS v FROM exp09_s_date WHERE id='seed'</select>
        </mapper>
        """;
        try(var in=new ByteArrayInputStream(xml.getBytes(StandardCharsets.UTF_8))){new XMLMapperBuilder(in,c,"supp.xml",c.getSqlFragments()).parse();}
        catch(IOException e){throw new UncheckedIOException(e);}
        return new SqlSessionFactoryBuilder().build(c);
    }
    static void registry()throws Exception{
        for(String id:new String[]{"only","both","only-both","both-only"}){
            Configuration c=new Configuration();var r=c.getTypeHandlerRegistry();
            if(id.startsWith("only"))r.register(OnlyBigint.class);else r.register(Both.class);
            if(id.equals("only-both"))r.register(Both.class);
            if(id.equals("both-only"))r.register(OnlyBigint.class);
            Evidence.emit("SUP_REG",id,r.getTypeHandler(Instant.class).getClass().getName(),r.getTypeHandler(Instant.class,JdbcType.BIGINT).getClass().getName(),r.getTypeHandler(Instant.class,JdbcType.TIMESTAMP).getClass().getName());
        }
        try(SqlSession s=registryFactory().openSession(true)){
            Evidence.emit("SUP_STATE","registry",String.join("|",Evidence.state(s.getConnection())));
            for(String path:new String[]{"auto","explicitRead"}){
                Trace.begin(path);
                try{DateBean v=s.selectOne("supp."+path);Evidence.emit("SUP_DATE",path,Evidence.cls(v.getV()),Evidence.norm(v.getV()));}
                finally{Trace.end();s.clearCache();}
            }
        }
    }
    static void calendar()throws Exception{
        for(String zone:new String[]{"UTC","Asia/Shanghai","America/New_York","Europe/London","Asia/Kolkata","-05:00"}){
            var d=new UnpooledDataSource("com.mysql.cj.jdbc.Driver",Evidence.URL,Evidence.props("K3"));
            try(SqlSession s=NativeMain.factory(Trace.dataSource(d)).openSession(true)){
                try(Statement q=s.getConnection().createStatement()){q.execute("SET SESSION time_zone='"+zone+"'");}
                String key="cal-"+zone.replaceAll("[^A-Za-z0-9]","_");
                Evidence.emit("SUP_STATE",key,String.join("|",Evidence.state(s.getConnection())));
                for(String sample:new String[]{"2026-12-31T17:30:00Z","2026-07-01T17:30:00Z"}){
                    String id=key+(sample.contains("-12-")?"-T1":"-T2");Instant t=Instant.parse(sample);
                    Trace.begin(id+"-W");try{NativeMain.NATIVE.write(s,Paths.H02,id,t);}finally{Trace.end();}
                    Trace.begin(id+"-R");Object result;try{result=NativeMain.NATIVE.read(s,Paths.H02,id);}finally{Trace.end();}
                    Evidence.emit("SUP_CAL",id,Evidence.norm(t),Evidence.norm(result));
                }
            }
        }
    }
    static void representative(String prefix)throws Exception{
        if(!prefix.matches("[a-z0-9-]+"))throw new IllegalArgumentException("prefix");
        for(String k:new String[]{"K1","K2","K3"}){
            var ds=new UnpooledDataSource("com.mysql.cj.jdbc.Driver",Evidence.URL,Evidence.props(k));
            try(SqlSession s=MatrixMain.factory(Trace.dataSource(ds)).openSession(true)){
                Connection c=s.getConnection();
                Evidence.emit("SUP_REP_STATE",k,String.join("|",Evidence.state(c)));
                for(String method:new String[]{"mapper","raw"})for(String col:new String[]{"ts6","dt6"})for(String sample:new String[]{"2026-12-31T17:30:00Z","2026-07-01T17:30:00Z"}){
                    String id=prefix+"-"+k+"-"+method+"-"+col+(sample.contains("-12-")?"-T1":"-T2");Instant t=Instant.parse(sample);
                    Trace.begin(id+"-W");
                    try{
                        if(method.equals("mapper")){
                            if(s.insert("matrix.wW01"+col,MatrixMain.params(id,t))!=1)throw new SQLException("insert count");
                        }else try(PreparedStatement q=c.prepareStatement("INSERT INTO exp09_matrix(id,"+col+") VALUES (?,?)")){
                            q.setString(1,id);q.setTimestamp(2,Timestamp.from(t));if(q.executeUpdate()!=1)throw new SQLException("insert count");
                        }
                    }finally{Trace.end();}
                    Object v;Trace.begin(id+"-R");
                    try{
                        if(method.equals("mapper")){
                            NativeMain.Value x=s.selectOne("matrix.rW01"+col,MatrixMain.params(id,t));if(x==null)throw new SQLException("missing row");v=x.getValue();
                        }else try(PreparedStatement q=c.prepareStatement("SELECT "+col+" AS v FROM exp09_matrix WHERE id=?")){
                            q.setString(1,id);try(ResultSet r=q.executeQuery()){if(!r.next())throw new SQLException("missing row");v=r.getTimestamp("v").toInstant();if(r.next())throw new SQLException("extra row");}
                        }
                    }finally{Trace.end();}
                    Evidence.emit("SUP_REP_VALUE",id,Evidence.norm(v));
                }
            }
        }
    }
    public static void main(String[] a)throws Exception{
        if(a.length==0||a.length>2)throw new IllegalArgumentException("registry/calendar/representative");env();
        switch(a[0]){case "registry"->registry();case "calendar"->calendar();case "representative"->{if(a.length!=2)throw new IllegalArgumentException("prefix");representative(a[1]);}default->throw new IllegalArgumentException(a[0]);}
        Evidence.emit("SUP_END",a[0]);
    }
}
