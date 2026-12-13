package io.github.valuetodays.datetime.persistence;

import com.baomidou.mybatisplus.annotation.*;
import java.time.*;

@TableName(value="exp09_app_audit",autoResultMap=true)
public class AuditEntity {
    @TableId(type=IdType.INPUT) private String id;
    private String payload;
    @TableField(fill=FieldFill.INSERT,updateStrategy=FieldStrategy.NEVER) private Instant createdAt;
    @TableField(fill=FieldFill.INSERT_UPDATE) private Instant updatedAt;
    @TableField(fill=FieldFill.INSERT,updateStrategy=FieldStrategy.NEVER) private LocalDateTime createdLocal;
    @TableField(fill=FieldFill.INSERT_UPDATE) private LocalDateTime updatedLocal;
    @TableField(fill=FieldFill.INSERT) private Instant wrongType;
    private Instant noFill;
    public String getId(){return id;} public void setId(String v){id=v;}
    public String getPayload(){return payload;} public void setPayload(String v){payload=v;}
    public Instant getCreatedAt(){return createdAt;} public void setCreatedAt(Instant v){createdAt=v;}
    public Instant getUpdatedAt(){return updatedAt;} public void setUpdatedAt(Instant v){updatedAt=v;}
    public LocalDateTime getCreatedLocal(){return createdLocal;} public void setCreatedLocal(LocalDateTime v){createdLocal=v;}
    public LocalDateTime getUpdatedLocal(){return updatedLocal;} public void setUpdatedLocal(LocalDateTime v){updatedLocal=v;}
    public Instant getWrongType(){return wrongType;} public void setWrongType(Instant v){wrongType=v;}
    public Instant getNoFill(){return noFill;} public void setNoFill(Instant v){noFill=v;}
    static AuditEntity of(String id,String payload){AuditEntity e=new AuditEntity();e.id=id;e.payload=payload;return e;}
}
