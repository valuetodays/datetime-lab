package io.github.valuetodays.datetime.springlab;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration(proxyBeanMethods = false)
@EnableScheduling
@ConditionalOnProperty(name = "lab.scheduling.enabled", havingValue = "true")
public class ScheduleConfiguration {
    @Bean
    BusinessSchedule businessSchedule() {
        return new BusinessSchedule();
    }
}
