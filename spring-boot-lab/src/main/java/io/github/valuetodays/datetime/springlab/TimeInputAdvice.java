package io.github.valuetodays.datetime.springlab;

import org.springframework.http.HttpStatus;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.bind.annotation.*;
import java.time.DateTimeException;
import java.util.Map;

@RestControllerAdvice(assignableTypes = TimeController.class)
public class TimeInputAdvice {
    @ExceptionHandler({DateTimeException.class, IllegalArgumentException.class,
            HttpMessageNotReadableException.class, MissingServletRequestParameterException.class,
            MethodArgumentTypeMismatchException.class})
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Map<String, String> invalidTime(Exception ignored) {
        return Map.of("code", "INVALID_TIME_INPUT");
    }
}
