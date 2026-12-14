package io.github.valuetodays.datetime.ordercross;

import io.github.valuetodays.datetime.orderapi.ApiErrorResponse;
import org.springframework.core.annotation.Order;
import org.springframework.http.ResponseEntity;
import org.springframework.transaction.CannotCreateTransactionException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

/** Only a specifically identified guard rejection is the planned negative response. */
@RestControllerAdvice
@Order(org.springframework.core.Ordered.HIGHEST_PRECEDENCE)
public class Exp13GuardAdvice {
    @ExceptionHandler(CannotCreateTransactionException.class)
    public ResponseEntity<ApiErrorResponse> rejected(CannotCreateTransactionException failure) {
        if (!Exp13SessionGuard.isRejection(failure)) throw failure;
        return ResponseEntity.status(409).body(new ApiErrorResponse(
                Exp13SessionGuard.REJECTION, "actual JDBC Session violates the K3 contract"));
    }
}
