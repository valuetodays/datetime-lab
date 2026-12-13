package io.github.valuetodays.datetime.persistence;

import java.lang.reflect.*;
import java.sql.*;
import java.util.*;
import javax.sql.DataSource;
import com.mysql.cj.jdbc.ClientPreparedStatement;

/** Records the real delegate method and binding metadata, without modifying arguments. */
public final class Trace {
    private Trace(){}
    private static final ThreadLocal<String> KEY=new ThreadLocal<>();
    public static void begin(String key){if(KEY.get()!=null)throw new IllegalStateException("nested case");KEY.set(key);}
    public static void end(){KEY.remove();}
    private static void log(String...a){String k=KEY.get();if(k!=null){String[] b=new String[a.length+1];b[0]=k;System.arraycopy(a,0,b,1,a.length);Evidence.emit("TRACE",b);}}
    public static void mapping(String statement,String sql,String params,String results){log("MAP",statement,sql,params,results);}
    @SuppressWarnings("unchecked")
    private static <T> T wrap(Class<T> type,T target){
        return (T)Proxy.newProxyInstance(type.getClassLoader(),new Class<?>[]{type},(proxy,m,args)->{
            String name=m.getName();
            if(name.equals("equals"))return proxy==args[0];
            if(name.equals("hashCode"))return System.identityHashCode(proxy);
            Object out;
            try{out=m.invoke(target,args);}catch(InvocationTargetException e){
                if(target instanceof PreparedStatement || target instanceof ResultSet)log("ERROR",name,args==null||args.length==0?"-":String.valueOf(args[0]),Evidence.diagnostics(e.getCause()));
                throw e.getCause();
            }
            if(target instanceof Connection && (name.equals("commit")||name.equals("rollback")))log("TX",name);
            if(target instanceof PreparedStatement ps && name.startsWith("set") && args!=null && args.length>=2 && args[0] instanceof Integer index){
                String binding=ps.unwrap(ClientPreparedStatement.class).getQueryBindings().getBindValues()[index-1].getMysqlType().name();
                StringJoiner signature=new StringJoiner(",");for(Class<?> c:m.getParameterTypes())signature.add(c.getName());
                log("BIND",name,signature.toString(),String.valueOf(index),Evidence.cls(args[1]),Evidence.norm(args[1]),binding,
                    args.length>2 && args[2] instanceof Calendar c?c.getTimeZone().getID():"-");
            }
            if(target instanceof ResultSet && (name.equals("next")||name.equals("wasNull")||name.startsWith("get")) && !name.equals("getMetaData")&&!name.equals("getStatement")){
                StringJoiner signature=new StringJoiner(",");for(Class<?> c:m.getParameterTypes())signature.add(c.getName());
                log("READ",name,signature.toString(),args==null?"-":String.valueOf(args[0]),Evidence.cls(out),Evidence.norm(out),Evidence.raw(out),
                    args!=null && args.length>1 && args[1] instanceof Class<?> c?c.getName():
                    args!=null && args.length>1 && args[1] instanceof Calendar cal?cal.getTimeZone().getID():"-");
            }
            if(target instanceof PreparedStatement ps && name.startsWith("execute")){
                SQLWarning w=ps.getWarnings();log("EXEC",name,ps.unwrap(ClientPreparedStatement.class).getClass().getName(),w==null?"-":Evidence.diagnostics(w));
            }
            if(out instanceof Connection c && name.equals("getConnection") && target instanceof DataSource)return wrap(Connection.class,c);
            if(out instanceof PreparedStatement p && name.equals("prepareStatement")){log("SQL",String.valueOf(args[0]));return wrap(PreparedStatement.class,p);}
            if(out instanceof ResultSet r && target instanceof PreparedStatement)return wrap(ResultSet.class,r);
            return out;
        });
    }
    public static DataSource dataSource(DataSource d){return wrap(DataSource.class,d);}
}
