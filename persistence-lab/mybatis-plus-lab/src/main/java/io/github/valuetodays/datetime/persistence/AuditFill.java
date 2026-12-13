package io.github.valuetodays.datetime.persistence;

import com.baomidou.mybatisplus.core.handlers.MetaObjectHandler;
import org.apache.ibatis.reflection.MetaObject;
import java.time.*;

/** The scenario sets an explicit Clock before each mapper call. No database time is an oracle. */
public final class AuditFill implements MetaObjectHandler {
    private Clock clock=Clock.systemUTC();
    private boolean enabled,overwrite;
    private String key;
    void configure(String key,Clock clock,boolean enabled,boolean overwrite){
        this.key=key;this.clock=clock;this.enabled=enabled;this.overwrite=overwrite;
    }
    @Override public boolean openInsertFill(org.apache.ibatis.mapping.MappedStatement statement){return enabled;}
    @Override public boolean openUpdateFill(org.apache.ibatis.mapping.MappedStatement statement){return enabled;}
    @Override public void insertFill(MetaObject m){
        emit("INSERT_BEFORE",m);
        Instant now=Instant.now(clock);LocalDateTime local=LocalDateTime.ofInstant(now,clock.getZone());
        strictInsertFill(m,"createdAt",Instant.class,now);
        strictInsertFill(m,"updatedAt",Instant.class,now);
        strictInsertFill(m,"createdLocal",LocalDateTime.class,local);
        strictInsertFill(m,"updatedLocal",LocalDateTime.class,local);
        strictInsertFill(m,"wrongType",LocalDateTime.class,local);
        strictInsertFill(m,"noFill",Instant.class,now);
        emit("INSERT_AFTER",m);
    }
    @Override public void updateFill(MetaObject m){
        emit("UPDATE_BEFORE",m);
        Instant now=Instant.now(clock);LocalDateTime local=LocalDateTime.ofInstant(now,clock.getZone());
        if(overwrite){setFieldValByName("updatedAt",now,m);setFieldValByName("updatedLocal",local,m);}
        else {strictUpdateFill(m,"updatedAt",Instant.class,now);strictUpdateFill(m,"updatedLocal",LocalDateTime.class,local);}
        emit("UPDATE_AFTER",m);
    }
    private void emit(String stage,MetaObject m){
        Evidence.emit("FILL",key,stage,clock.getZone().getId(),
            Evidence.norm(m.getValue("createdAt")),Evidence.norm(m.getValue("updatedAt")),
            Evidence.norm(m.getValue("createdLocal")),Evidence.norm(m.getValue("updatedLocal")),
            Evidence.norm(m.getValue("wrongType")),Evidence.norm(m.getValue("noFill")));
    }
}
