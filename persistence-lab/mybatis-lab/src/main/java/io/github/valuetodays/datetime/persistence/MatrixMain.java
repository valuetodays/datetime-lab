package io.github.valuetodays.datetime.persistence;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.sql.*;
import java.time.*;
import java.util.*;
import javax.sql.DataSource;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.*;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;
import org.apache.ibatis.type.*;

/** Independent seeded read/write matrix: explicit MyBatis mappings versus handwritten JDBC. */
public final class MatrixMain {
    private static final Set<String> COLS=Set.of("dt6","ts6","day","tm6","num","dt0","dt3","ts0","ts3");
    private static final String TABLE="exp09_matrix";
    private MatrixMain(){}
    static Map<String,Object> params(String id,Object value){Map<String,Object> p=new HashMap<>();p.put("id",id);p.put("value",value);return p;}
    static SqlSessionFactory factory(DataSource ds){
        Configuration c=new Configuration(new Environment("matrix",new JdbcTransactionFactory(),ds));
        c.setCacheEnabled(false);c.setLocalCacheScope(LocalCacheScope.STATEMENT);c.setReturnInstanceForEmptyRow(true);
        StringBuilder x=new StringBuilder("<?xml version=\"1.0\" encoding=\"UTF-8\"?><!DOCTYPE mapper PUBLIC \"-//mybatis.org//DTD Mapper 3.0//EN\" \"https://mybatis.org/dtd/mybatis-3-mapper.dtd\"><mapper namespace=\"matrix\">");
        for(Paths p:Paths.values()){
            String h=p.handler==null?"":" typeHandler=\""+p.handler.getName()+"\"";
            x.append("<resultMap id=\"m").append(p.name()).append("\" type=\"").append(NativeMain.Value.class.getName()).append("\"><result property=\"value\" column=\"v\" javaType=\"").append(p.type.getName()).append("\"").append(h).append("/></resultMap>");
        }
        for(Paths p:Paths.values())for(String col:COLS){
            String h=p.handler==null?"":",typeHandler="+p.handler.getName(),id=p.name()+col;
            x.append("<insert id=\"w").append(id).append("\">INSERT INTO ").append(TABLE).append("(id,").append(col)
                .append(") VALUES (#{id,javaType=java.lang.String},#{value,javaType=").append(p.type.getName()).append(h).append(",jdbcType=").append(jdbc(col)).append("})</insert>");
            // Explicit jdbcType for legacy Date DATE/TIME would select the special handlers; G02 uses default mappings instead.
            // Dedicated legacy DATE/TIME paths are constructed in the registry tests.
            x.append("<select id=\"r").append(id).append("\" resultMap=\"m").append(p.name()).append("\">SELECT ").append(col)
                .append(" AS v FROM ").append(TABLE).append(" WHERE id=#{id,javaType=java.lang.String}</select>");
        }
        x.append("</mapper>");
        // Core capability survey intentionally leaves the parameter JdbcType unset (same default as native core).
        String xml=x.toString().replaceAll(",jdbcType=(TIMESTAMP|DATE|TIME|BIGINT)", "");
        try(InputStream in=new ByteArrayInputStream(xml.getBytes(StandardCharsets.UTF_8))){
            new XMLMapperBuilder(in,c,"exp09-matrix.xml",c.getSqlFragments()).parse();
        }catch(IOException ex){throw new UncheckedIOException(ex);}
        return new SqlSessionFactoryBuilder().build(c);
    }
    static String jdbc(String col){return col.startsWith("dt")||col.startsWith("ts")?"TIMESTAMP":col.equals("day")?"DATE":col.startsWith("tm")?"TIME":"BIGINT";}
    static Object input(Paths p,String sample){
        if(sample.equals("NULL"))return null;
        if(sample.equals("MIN")||sample.equals("MAX")){
            if(p!=Paths.H04&&p!=Paths.H05)throw new IllegalArgumentException("range path");
            return Handlers.decode(sample.equals("MIN")?Long.MIN_VALUE:Long.MAX_VALUE,p==Paths.H04?1000:1000000);
        }
        if(sample.startsWith("NY:") && p==Paths.H06)return LocalDateTime.ofInstant(Instant.parse(sample.substring(3)),ZoneId.of("America/New_York"));
        return p.input(sample);
    }
    static void bind(PreparedStatement s,Paths p,Object v)throws SQLException{
        if(v==null){s.setNull(2,Types.OTHER);return;}
        switch(p){
            case W01 -> s.setTimestamp(2,Timestamp.from((Instant)v));
            case W02 -> s.setTimestamp(2,(Timestamp)v);
            case W03 -> s.setTimestamp(2,new Timestamp(((java.util.Date)v).getTime()));
            case W04,W05,W06,W07,W08 -> s.setObject(2,v);
            case W09 -> s.setLong(2,(Long)v);
            default -> throw new IllegalArgumentException("raw default paths only");
        }
    }
    static Object read(ResultSet r,Paths p)throws SQLException{
        return switch(p){
            case W01 -> {Timestamp t=r.getTimestamp("v");yield t==null?null:t.toInstant();}
            case W02 -> r.getTimestamp("v");
            case W03 -> {Timestamp t=r.getTimestamp("v");yield t==null?null:new java.util.Date(t.getTime());}
            case W04 -> r.getObject("v",OffsetDateTime.class);
            case W05 -> r.getObject("v",ZonedDateTime.class);
            case W06 -> r.getObject("v",LocalDateTime.class);
            case W07 -> r.getObject("v",LocalDate.class);
            case W08 -> r.getObject("v",LocalTime.class);
            case W09 -> {long x=r.getLong("v");yield r.wasNull()?null:x;}
            default -> throw new IllegalArgumentException("raw default paths only");
        };
    }
    static String epoch(Object v){
        Instant t=null;
        if(v instanceof Instant x)t=x;else if(v instanceof Timestamp x)t=x.toInstant();else if(v instanceof java.util.Date x)t=x.toInstant();
        else if(v instanceof OffsetDateTime x)t=x.toInstant();else if(v instanceof ZonedDateTime x)t=x.toInstant();
        return t==null?"-":t.getEpochSecond()+":"+String.format(java.util.Locale.ROOT,"%09d",t.getNano());
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=4||!Set.of("mapper","raw","plain").contains(args[0])||!Set.of("client","server").contains(args[1])||!Set.of("round","truncate").contains(args[2]))throw new IllegalArgumentException("mode protocol precision input");
        String mode=args[0];
        Properties prop=Evidence.props("K3");prop.setProperty("useServerPrepStmts",String.valueOf(args[1].equals("server")));
        if(args[2].equals("truncate"))prop.setProperty("sessionVariables","sql_mode='ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,TIME_TRUNCATE_FRACTIONAL'");
        DataSource ds=new UnpooledDataSource("com.mysql.cj.jdbc.Driver",Evidence.URL,prop);
        if(!mode.equals("plain"))ds=Trace.dataSource(ds);
        SqlSessionFactory f=factory(ds);
        Evidence.emit("MATRIX_ENV",ZoneId.systemDefault().getId(),System.getProperty("java.runtime.version"),System.getProperty("java.vendor"),java.time.zone.ZoneRulesProvider.getVersions("America/New_York").lastKey());
        try(SqlSession session=f.openSession(true)){
            Connection c=session.getConnection();Evidence.emit("MATRIX_STATE",Evidence.state(c));
            int count=0;Set<String> keys=new HashSet<>();
            for(String line:Files.readAllLines(Path.of(args[3]),StandardCharsets.UTF_8)){
                String[] a=line.split("\t",-1);
                if(a.length!=6||!keys.add(a[0])||!a[2].matches("[A-Za-z0-9_-]+")||!COLS.contains(a[4])||!Set.of("W","R","I").contains(a[1]))throw new IllegalArgumentException("bad matrix fixture");
                String key=a[0],op=a[1],row=a[2],col=a[4],statement=a[3]+col;
                Paths p=Paths.valueOf(a[3]);Object v=input(p,a[5]),result=null;String handler="-",status="OK",diagnostic="-";
                Trace.begin(key);
                try{
                    if(op.equals("I")){
                        try(PreparedStatement s=c.prepareStatement("SELECT "+col+" AS v FROM "+TABLE+" WHERE id=?")){
                            s.setString(1,row);try(ResultSet r=s.executeQuery()){if(!r.next())throw new SQLException("missing independent seed");result=r.getObject("v",Instant.class);}
                        }
                    }else if(mode.equals("raw")){
                        if(op.equals("W"))try(PreparedStatement s=c.prepareStatement("INSERT INTO "+TABLE+"(id,"+col+") VALUES (?,?)")){
                            s.setString(1,row);bind(s,p,v);if(s.executeUpdate()!=1)throw new SQLException("insert count");
                        }else try(PreparedStatement s=c.prepareStatement("SELECT "+col+" AS v FROM "+TABLE+" WHERE id=?")){
                            s.setString(1,row);try(ResultSet r=s.executeQuery()){if(!r.next())throw new SQLException("missing seed");result=read(r,p);if(r.next())throw new SQLException("extra seed");}
                        }
                    }else if(op.equals("W")){
                        String name="matrix.w"+statement;handler=f.getConfiguration().getMappedStatement(name).getBoundSql(params(row,v)).getParameterMappings().get(1).getTypeHandler().getClass().getName();
                        if(session.insert(name,params(row,v))!=1)throw new SQLException("insert count");
                    }else{
                        String name="matrix.r"+statement;handler=f.getConfiguration().getMappedStatement(name).getResultMaps().getFirst().getResultMappings().getFirst().getTypeHandler().getClass().getName();
                        NativeMain.Value r=session.selectOne(name,params(row,v));if(r==null)throw new SQLException("missing seed");result=r.getValue();
                    }
                }catch(Exception ex){status="ERROR";diagnostic=Evidence.diagnostics(ex);session.rollback(true);}
                finally{Trace.end();session.clearCache();}
                Evidence.emit("MATRIX_CASE",key,op,row,p.name(),col,Evidence.cls(v),Evidence.norm(v),handler,status,Evidence.cls(result),Evidence.norm(result),Evidence.raw(result),diagnostic,epoch(v),epoch(result));
                count++;
            }
            Evidence.emit("MATRIX_END_STATE",Evidence.state(c));Evidence.emit("MATRIX_END",Integer.toString(count));
        }
    }
}
