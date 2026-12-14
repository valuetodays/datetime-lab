package io.github.valuetodays.datetime.orderapi;

import java.io.IOException;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

public record PaymentRequest(@JsonDeserialize(using = PaymentRequest.OffsetText.class) OffsetDateTime paidAt) {
    /** Require a JSON string with an explicit offset; do not accept numeric epoch coercion. */
    public static final class OffsetText extends JsonDeserializer<OffsetDateTime> {
        @Override
        public OffsetDateTime deserialize(JsonParser parser, DeserializationContext context) throws IOException {
            if (!parser.hasToken(JsonToken.VALUE_STRING)) {
                return (OffsetDateTime) context.handleUnexpectedToken(OffsetDateTime.class, parser);
            }
            String value = parser.getText();
            try {
                return OffsetDateTime.parse(value);
            } catch (DateTimeParseException ex) {
                throw context.weirdStringException(value, OffsetDateTime.class, "explicit ISO offset required");
            }
        }
    }
}
