package io.github.valuetodays.datetime.persistence;
import com.baomidou.mybatisplus.annotation.*;
import java.time.Instant;
@TableName(value="exp09_s_epoch",autoResultMap=true)
public class SupplementEpoch {
    @TableId(type=IdType.INPUT) private String id;
    public String getId(){return id;} public void setId(String x){id=x;}
    private Instant v; public Instant getV(){return v;} public void setV(Instant x){v=x;}
}
