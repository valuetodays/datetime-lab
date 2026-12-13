package io.github.valuetodays.datetime.persistence;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.sql.*;
import java.time.*;
import java.util.Map;
import org.apache.ibatis.type.*;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.*;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

/** Deliberately wrong contracts. The independent CLI must see the stored mismatch. */
public final class NegativeMain {
    static final Instant T=Instant.parse("2026-12-31T17:30:00Z");
    static final ZoneId B=ZoneId.of("Asia/Shanghai");
    public static final class Shifted extends BaseTypeHandler<Instant>{
        private Instant decode(Timestamp t){return t==null?null:t.toInstant().minusSeconds(28800);}
        @Override public void setNonNullParameter(PreparedStatement s,int i,Instant v,JdbcType t)throws SQLException{s.setTimestamp(i,Timestamp.from(v.plusSeconds(28800)));}
        @Override public Instant getNullableResult(ResultSet r,String c)throws SQLException{return decode(r.getTimestamp(c));}
        @Override public Instant getNullableResult(ResultSet r,int c)throws SQLException{return decode(r.getTimestamp(c));}
        @Override public Instant getNullableResult(CallableStatement r,int c)throws SQLException{return decode(r.getTimestamp(c));}
    }
    private static SqlSessionFactory factory(){
        var d=new UnpooledDataSource("com.mysql.cj.jdbc.Driver",Evidence.URL,Evidence.props("K3"));
        Configuration c=new Configuration(new Environment("negative",new JdbcTransactionFactory(),Trace.dataSource(d)));
        c.setCacheEnabled(false);c.setLocalCacheScope(LocalCacheScope.STATEMENT);
        StringBuilder xml=new StringBuilder("<?xml version=\"1.0\" encoding=\"UTF-8\"?><!DOCTYPE mapper PUBLIC \"-//mybatis.org//DTD Mapper 3.0//EN\" \"https://mybatis.org/dtd/mybatis-3-mapper.dtd\"><mapper namespace=\"negative\">");
        String[] types={"java.time.Instant","java.time.LocalDateTime","java.time.LocalDateTime","java.lang.Long"};
        String[] cols={"ts","dt","dt","num"};
        for(int i=0;i<4;i++){
            String h=i==0?" typeHandler=\""+Shifted.class.getName()+"\"":"";
            xml.append("<resultMap id=\"r").append(i).append("\" type=\"").append(NativeMain.Value.class.getName()).append("\"><result property=\"value\" column=\"v\" javaType=\"").append(types[i]).append("\"").append(h).append("/></resultMap>");
        }
        for(int i=0;i<4;i++){
            String h=i==0?",typeHandler="+Shifted.class.getName():"";
            xml.append("<insert id=\"w").append(i).append("\">INSERT INTO exp09_neg(id,").append(cols[i]).append(") VALUES(#{id},#{value,javaType=").append(types[i]).append(h).append("})</insert>");
            xml.append("<select id=\"s").append(i).append("\" resultMap=\"r").append(i).append("\">SELECT ").append(cols[i]).append(" AS v FROM exp09_neg WHERE id=#{id}</select>");
        }
        xml.append("</mapper>");
        try(InputStream in=new ByteArrayInputStream(xml.toString().getBytes(StandardCharsets.UTF_8))){new XMLMapperBuilder(in,c,"negative.xml",c.getSqlFragments()).parse();}
        catch(IOException e){throw new UncheckedIOException(e);}
        return new SqlSessionFactoryBuilder().build(c);
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=0)throw new IllegalArgumentException("no args");
        try(SqlSession s=factory().openSession(true)){
            Evidence.emit("NEG_STATE",Evidence.state(s.getConnection()));
            Object[] inputs={T,LocalDateTime.ofInstant(T,B),LocalDateTime.ofInstant(T,ZoneOffset.UTC),T.getEpochSecond()};
            for(int i=0;i<4;i++){
                String key=String.format("NEG%02d",i+3);
                Trace.begin(key+"-W");try{if(s.insert("negative.w"+i,Map.of("id",key,"value",inputs[i]))!=1)throw new IllegalStateException("insert");}finally{Trace.end();}
                Trace.begin(key+"-R");Object v;try{NativeMain.Value r=s.selectOne("negative.s"+i,Map.of("id",key));if(r==null)throw new IllegalStateException("missing");v=r.getValue();}finally{Trace.end();}
                Instant actual=switch(i){case 0->(Instant)v;case 1->((LocalDateTime)v).toInstant(ZoneOffset.UTC);case 2->((LocalDateTime)v).atZone(B).toInstant();case 3->Instant.ofEpochMilli((Long)v);default->throw new IllegalStateException();};
                Evidence.emit("NEG_CASE",key,Evidence.norm(inputs[i]),Evidence.norm(v),Evidence.norm(actual));
            }
            Evidence.emit("NEG_END_STATE",Evidence.state(s.getConnection()));
        }
        Evidence.emit("NEG_END","4");
    }
}
