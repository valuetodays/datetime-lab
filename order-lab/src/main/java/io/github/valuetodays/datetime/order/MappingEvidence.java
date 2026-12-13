package io.github.valuetodays.datetime.order;

import java.sql.Connection;
import java.util.StringJoiner;
import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.*;
import org.apache.ibatis.reflection.SystemMetaObject;
import io.github.valuetodays.datetime.persistence.Trace;

/** Observes the statement that is actually prepared, not a synthetic mapper invocation. */
@Intercepts(@Signature(type=StatementHandler.class,method="prepare",args={Connection.class,Integer.class}))
public final class MappingEvidence implements Interceptor {
    @Override public Object intercept(Invocation invocation)throws Throwable{
        var handler=(StatementHandler)invocation.getTarget();
        var ms=(MappedStatement)SystemMetaObject.forObject(handler).getValue("delegate.mappedStatement");
        var bound=handler.getBoundSql();
        StringJoiner params=new StringJoiner(";");
        for(var p:bound.getParameterMappings()){
            params.add(p.getProperty()+"|"+String.valueOf(p.getJdbcType())+"|"+p.getTypeHandler().getClass().getName());
        }
        StringJoiner results=new StringJoiner(";");
        for(var rm:ms.getResultMaps()){
            for(var r:rm.getResultMappings()){
                results.add(rm.getId()+"|"+r.getProperty()+"|"+r.getColumn()+"|"+String.valueOf(r.getJdbcType())+"|"+r.getTypeHandler().getClass().getName());
            }
        }
        Trace.mapping(ms.getId(),bound.getSql(),params.toString(),results.toString());
        return invocation.proceed();
    }
}
