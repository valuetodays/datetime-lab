package io.github.valuetodays.datetime.orderapi;

import java.sql.Connection;
import java.util.StringJoiner;
import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.reflection.SystemMetaObject;

/** Captures the actual MyBatis MappedStatement, BoundSql and TypeHandlers. */
@Intercepts(@Signature(type = StatementHandler.class, method = "prepare",
        args = {Connection.class, Integer.class}))
public final class Exp12MappingEvidence implements Interceptor {
    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        StatementHandler handler = (StatementHandler) invocation.getTarget();
        MappedStatement statement = (MappedStatement) SystemMetaObject.forObject(handler)
                .getValue("delegate.mappedStatement");
        var bound = handler.getBoundSql();
        StringJoiner parameters = new StringJoiner(";");
        for (var mapping : bound.getParameterMappings()) {
            parameters.add(mapping.getProperty() + "|" + mapping.getJdbcType() + "|"
                    + mapping.getTypeHandler().getClass().getName());
        }
        StringJoiner results = new StringJoiner(";");
        for (var resultMap : statement.getResultMaps()) {
            for (var mapping : resultMap.getResultMappings()) {
                results.add(resultMap.getId() + "|" + mapping.getProperty() + "|"
                        + mapping.getColumn() + "|" + mapping.getJdbcType() + "|"
                        + mapping.getTypeHandler().getClass().getName());
            }
        }
        Exp12Evidence.emit("MAP", statement.getId(), bound.getSql(),
                parameters.toString(), results.toString());
        return invocation.proceed();
    }
}
