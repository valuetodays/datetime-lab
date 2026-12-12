package io.github.valuetodays.datetime.springlab;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import java.time.Clock;
import java.time.ZoneOffset;

@TestConfiguration(proxyBeanMethods = false)
class FixedTimeTestConfiguration {
    @Bean
    @Primary
    Clock fixedTestClock() {
        return Clock.fixed(LabFixtures.T0, ZoneOffset.UTC);
    }
}
