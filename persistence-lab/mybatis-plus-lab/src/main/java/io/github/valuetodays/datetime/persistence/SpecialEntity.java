package io.github.valuetodays.datetime.persistence;
import com.baomidou.mybatisplus.annotation.*;
import org.apache.ibatis.type.JdbcType;
import java.time.Instant;
@TableName(value="exp09_special",autoResultMap=true)
public class SpecialEntity {
    @TableId(type=IdType.INPUT) private String id;
    private String payload;
    private Instant ts;
    @TableField(value="epoch_ms",jdbcType=JdbcType.BIGINT,typeHandler=Handlers.EpochMillis.class)
    private Instant epochMs;
    @TableField(value="utc_dt",jdbcType=JdbcType.TIMESTAMP,typeHandler=Handlers.UtcDatetime.class)
    private Instant utcDt;
    public String getId(){return id;} public void setId(String v){id=v;}
    public String getPayload(){return payload;} public void setPayload(String v){payload=v;}
    public Instant getTs(){return ts;} public void setTs(Instant v){ts=v;}
    public Instant getEpochMs(){return epochMs;} public void setEpochMs(Instant v){epochMs=v;}
    public Instant getUtcDt(){return utcDt;} public void setUtcDt(Instant v){utcDt=v;}
    static SpecialEntity of(String id,String payload,Instant v){SpecialEntity e=new SpecialEntity();e.id=id;e.payload=payload;e.ts=v;e.epochMs=v;e.utcDt=v;return e;}
}
