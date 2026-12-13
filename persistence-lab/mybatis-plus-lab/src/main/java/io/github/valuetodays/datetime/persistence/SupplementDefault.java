package io.github.valuetodays.datetime.persistence;
import com.baomidou.mybatisplus.annotation.*;
import java.time.Instant;
import java.time.LocalDateTime;
@TableName(value="exp09_s_audit",autoResultMap=true)
public class SupplementDefault {
    @TableId(type=IdType.INPUT) private String id;
    public String getId(){return id;} public void setId(String x){id=x;}
    private Instant createdAt; public Instant getCreatedAt(){return createdAt;} public void setCreatedAt(Instant x){createdAt=x;}
    private LocalDateTime createdLocal;
    public LocalDateTime getCreatedLocal(){return createdLocal;} public void setCreatedLocal(LocalDateTime x){createdLocal=x;}
}
