package io.github.valuetodays.datetime.orderapi;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.util.ContentCachingRequestWrapper;
import org.springframework.web.util.ContentCachingResponseWrapper;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class Exp12HttpEvidenceFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {
        ContentCachingRequestWrapper cachedRequest = new ContentCachingRequestWrapper(request, 16 * 1024);
        ContentCachingResponseWrapper cachedResponse = new ContentCachingResponseWrapper(response);
        String caseId = request.getHeader("X-Exp12-Case");
        if (caseId == null || caseId.isBlank()) {
            caseId = request.getMethod() + " " + request.getRequestURI();
        }
        Exp12Evidence.begin(caseId);
        try {
            chain.doFilter(cachedRequest, cachedResponse);
        } finally {
            try {
                String requestBody = new String(cachedRequest.getContentAsByteArray(), StandardCharsets.UTF_8);
                String responseBody = new String(cachedResponse.getContentAsByteArray(), StandardCharsets.UTF_8);
                Exp12Evidence.emit("HTTP",
                        request.getMethod(),
                        request.getRequestURI(),
                        String.valueOf(request.getQueryString()),
                        String.valueOf(request.getHeader("X-Exp12-Case")),
                        String.valueOf(request.getContentType()),
                        String.valueOf(request.getHeader("Accept")),
                        requestBody,
                        Integer.toString(cachedResponse.getStatus()),
                        String.valueOf(cachedResponse.getContentType()),
                        String.valueOf(cachedResponse.getHeader("Location")),
                        String.valueOf(cachedResponse.getHeader("Cache-Control")),
                        responseBody);
                cachedResponse.copyBodyToResponse();
            } finally {
                Exp12Evidence.end();
            }
        }
    }
}
