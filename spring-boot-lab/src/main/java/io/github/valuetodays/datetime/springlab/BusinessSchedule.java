package io.github.valuetodays.datetime.springlab;

import org.springframework.scheduling.annotation.Scheduled;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class BusinessSchedule {
    private static final Logger log = LoggerFactory.getLogger(BusinessSchedule.class);

    @Scheduled(cron = "0 0 9 * * *")
    public void defaultZoneTask() {
        log.info("Default-zone sample task");
    }

    @Scheduled(cron = "0 0 9 * * *", zone = "Asia/Shanghai")
    public void businessZoneTask() {
        log.info("Explicit Shanghai-zone sample task");
    }
}
