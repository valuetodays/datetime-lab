package io.github.valuetodays.datetime.orderapi;

/** The DTO deliberately keeps the JSON string unchanged; parsing happens in the service boundary. */
public record PaymentRequest(String paidAt) {}
