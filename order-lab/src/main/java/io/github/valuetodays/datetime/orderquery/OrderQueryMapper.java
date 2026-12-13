package io.github.valuetodays.datetime.orderquery;

import java.util.List;

/** Explicit XML mapper; deliberately not annotated @Mapper (EXP-10 scan stays isolated). */
public interface OrderQueryMapper {
    List<String> idsTsCreated(QueryRequest request);
    long countTsCreated(QueryRequest request);
    List<String> idsTsPaid(QueryRequest request);
    long countTsPaid(QueryRequest request);
    List<String> idsTsExpired(QueryRequest request);
    long countTsExpired(QueryRequest request);
    List<String> idsTsSettlement(QueryRequest request);
    long countTsSettlement(QueryRequest request);
    List<String> idsDtCreated(QueryRequest request);
    long countDtCreated(QueryRequest request);
    List<String> idsDtPaid(QueryRequest request);
    long countDtPaid(QueryRequest request);
    List<String> idsDtExpired(QueryRequest request);
    long countDtExpired(QueryRequest request);
    List<String> idsDtSettlement(QueryRequest request);
    long countDtSettlement(QueryRequest request);
    List<String> idsUsCreated(QueryRequest request);
    long countUsCreated(QueryRequest request);
    List<String> idsUsPaid(QueryRequest request);
    long countUsPaid(QueryRequest request);
    List<String> idsUsExpired(QueryRequest request);
    long countUsExpired(QueryRequest request);
    List<String> idsUsSettlement(QueryRequest request);
    long countUsSettlement(QueryRequest request);
}
