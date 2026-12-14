package io.github.valuetodays.datetime.orderapi;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/exp12/{storage}/orders")
public class OrderApiController {
    private final Exp12OrderService service;

    public OrderApiController(Exp12OrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<OrderMutationResponse> create(
            @PathVariable String storage,
            @RequestBody CreateOrderRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(service.create(storage, request.orderId()));
    }

    @PostMapping("/{orderId}/payment")
    public OrderMutationResponse pay(
            @PathVariable String storage,
            @PathVariable String orderId,
            @RequestBody PaymentRequest request) {
        return service.pay(storage, orderId, request.paidAt());
    }

    @GetMapping("/{orderId}")
    public OrderApiResponse get(
            @PathVariable String storage,
            @PathVariable String orderId) {
        return service.get(storage, orderId);
    }
}
