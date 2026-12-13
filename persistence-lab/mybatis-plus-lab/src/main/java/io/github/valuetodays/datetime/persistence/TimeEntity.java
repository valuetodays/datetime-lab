package io.github.valuetodays.datetime.persistence;

import com.baomidou.mybatisplus.annotation.*;
import java.sql.Timestamp;
import java.time.*;
import java.util.Date;

@TableName(value="exp09_core",autoResultMap=true)
public class TimeEntity {
    @TableId(type=IdType.INPUT) private String id;
    public String getId(){return id;} public void setId(String id){this.id=id;}
    @TableField("v_instant") private Instant vInstant;
    public Instant getVInstant(){return vInstant;}
    public void setVInstant(Instant v){vInstant=v;}
    @TableField("v_timestamp") private Timestamp vTimestamp;
    public Timestamp getVTimestamp(){return vTimestamp;}
    public void setVTimestamp(Timestamp v){vTimestamp=v;}
    @TableField("v_date") private Date vDate;
    public Date getVDate(){return vDate;}
    public void setVDate(Date v){vDate=v;}
    @TableField("v_offset") private OffsetDateTime vOffset;
    public OffsetDateTime getVOffset(){return vOffset;}
    public void setVOffset(OffsetDateTime v){vOffset=v;}
    @TableField("v_zoned") private ZonedDateTime vZoned;
    public ZonedDateTime getVZoned(){return vZoned;}
    public void setVZoned(ZonedDateTime v){vZoned=v;}
    @TableField("v_local") private LocalDateTime vLocal;
    public LocalDateTime getVLocal(){return vLocal;}
    public void setVLocal(LocalDateTime v){vLocal=v;}
    @TableField("v_day") private LocalDate vDay;
    public LocalDate getVDay(){return vDay;}
    public void setVDay(LocalDate v){vDay=v;}
    @TableField("v_time") private LocalTime vTime;
    public LocalTime getVTime(){return vTime;}
    public void setVTime(LocalTime v){vTime=v;}
    @TableField("v_long") private Long vLong;
    public Long getVLong(){return vLong;}
    public void setVLong(Long v){vLong=v;}
    public static String property(Paths p){return switch(p){case W01 -> "vInstant";case W02 -> "vTimestamp";case W03 -> "vDate";case W04 -> "vOffset";case W05 -> "vZoned";case W06 -> "vLocal";case W07 -> "vDay";case W08 -> "vTime";case W09 -> "vLong";default -> throw new IllegalArgumentException("MP core only");};}
    public static TimeEntity of(String id,Paths p,Object v){
        TimeEntity e=new TimeEntity();e.id=id;
        switch(p){case W01 -> e.vInstant=(Instant)v;case W02 -> e.vTimestamp=(Timestamp)v;case W03 -> e.vDate=(Date)v;case W04 -> e.vOffset=(OffsetDateTime)v;case W05 -> e.vZoned=(ZonedDateTime)v;case W06 -> e.vLocal=(LocalDateTime)v;case W07 -> e.vDay=(LocalDate)v;case W08 -> e.vTime=(LocalTime)v;case W09 -> e.vLong=(Long)v;default -> throw new IllegalArgumentException("MP core only");}return e;
    }
    public Object value(Paths p){return switch(p){case W01 -> vInstant;case W02 -> vTimestamp;case W03 -> vDate;case W04 -> vOffset;case W05 -> vZoned;case W06 -> vLocal;case W07 -> vDay;case W08 -> vTime;case W09 -> vLong;default -> throw new IllegalArgumentException("MP core only");};}
}
