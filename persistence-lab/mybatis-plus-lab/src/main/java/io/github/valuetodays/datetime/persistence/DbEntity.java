package io.github.valuetodays.datetime.persistence;
import com.baomidou.mybatisplus.annotation.*;
import java.time.*;
@TableName(value="exp09_db_audit",autoResultMap=true)
public class DbEntity {
    @TableId(type=IdType.INPUT) private String id;
    private String payload;
    private Instant createdAt;
    private Instant updatedAt;
    private LocalDateTime createdLocal;
    private LocalDateTime updatedLocal;
    public String getId(){return id;} public void setId(String v){id=v;}
    public String getPayload(){return payload;} public void setPayload(String v){payload=v;}
    public Instant getCreatedAt(){return createdAt;} public void setCreatedAt(Instant v){createdAt=v;}
    public Instant getUpdatedAt(){return updatedAt;} public void setUpdatedAt(Instant v){updatedAt=v;}
    public LocalDateTime getCreatedLocal(){return createdLocal;} public void setCreatedLocal(LocalDateTime v){createdLocal=v;}
    public LocalDateTime getUpdatedLocal(){return updatedLocal;} public void setUpdatedLocal(LocalDateTime v){updatedLocal=v;}
    static DbEntity of(String id){DbEntity e=new DbEntity();e.id=id;e.payload="a";return e;}
}
