package io.github.valuetodays.datetime.springlab;

import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.*;
import java.time.*;
import java.util.Map;

@RestController
@RequestMapping("/lab/time")
public class TimeController {
    private final BusinessTimeService service;

    public TimeController(BusinessTimeService service) {
        this.service = service;
    }

    public record EventRequest(String eventAt) {}
    public record EventResponse(Instant eventAt) {}
    public record AppointmentRequest(String scheduledLocal, String businessZone) {}
    public record NativeEventRequest(OffsetDateTime eventAt) {}

    @GetMapping("/event")
    public EventResponse event(@RequestParam("at") String at) {
        return new EventResponse(service.event(at));
    }

    @PostMapping("/event")
    public EventResponse event(@RequestBody EventRequest request) {
        return new EventResponse(service.event(request.eventAt()));
    }

    @GetMapping("/date")
    public Map<String, LocalDate> date(@RequestParam("date")
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate date) {
        return Map.of("businessDate", date);
    }

    @GetMapping("/native/{date}")
    public Map<String, LocalDate> nativeDate(@PathVariable("date")
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate date) {
        return Map.of("businessDate", date);
    }

    @GetMapping("/native-event")
    public EventResponse nativeEvent(@RequestParam("at")
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) OffsetDateTime at) {
        return new EventResponse(at.toInstant());
    }

    @PostMapping("/native-event")
    public EventResponse nativeEvent(@RequestBody NativeEventRequest request) {
        if (request.eventAt() == null) {
            throw new IllegalArgumentException("eventAt is required");
        }
        return new EventResponse(request.eventAt().toInstant());
    }

    @PostMapping("/appointment")
    public BusinessTimeService.AppointmentTime appointment(@RequestBody AppointmentRequest request) {
        return service.appointment(request.scheduledLocal(), request.businessZone());
    }

    @GetMapping("/order")
    public BusinessTimeService.OrderTime order() {
        return service.order();
    }
}
