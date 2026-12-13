package io.github.valuetodays.datetime.orderquery;

import java.time.*;
import java.util.*;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import static io.github.valuetodays.datetime.orderquery.OrderQueryMain.*;

/** Final application report from actual independent total and child SELECT/COUNT outputs. */
final class QueryReport {
    private QueryReport(){}
    static List<String> labels(String kind,String label){
        if(kind.equals("day"))return List.of(label);
        var out=new ArrayList<String>();
        if(kind.equals("month")){
            YearMonth m=YearMonth.parse(label);
            for(int d=1;d<=m.lengthOfMonth();d++)out.add(m.atDay(d).toString());
        }else if(kind.equals("year")){
            Year y=Year.parse(label);
            for(int m=1;m<=12;m++)out.add(y.atMonth(m).toString());
        }else throw new IllegalArgumentException("REPORT_PERIOD");
        return List.copyOf(out);
    }
    static String childKey(Input q,String label){
        String[] fields=q.key().split("/",-1);
        if(fields.length!=7)throw new IllegalStateException("REPORT_KEY");
        fields[3]=q.kind().equals("year")?"month":"day";
        fields[4]=label;
        return String.join("/",fields);
    }
    static String digest(List<String> ids)throws Exception{
        var copy=new ArrayList<>(ids);Collections.sort(copy);
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(String.join("\n",copy).getBytes(StandardCharsets.UTF_8)));
    }
    static void emit(Input q,Map<String,Result> actual)throws Exception{
        var total=Objects.requireNonNull(actual.get(q.key()),"missing report total");
        List<String> labels=labels(q.kind(),q.label());
        List<String> union=new ArrayList<>();long sum=0;
        for(String label:labels){
            var child=Objects.requireNonNull(actual.get(q.kind().equals("day")?q.key():childKey(q,label)),"missing report bucket "+label);
            union.addAll(child.ids());sum=Math.addExact(sum,child.count());
            OrderQueryMain.emit("REPORT_BUCKET",q.key(),label,Long.toString(child.count()),Integer.toString(child.ids().size()),digest(child.ids()));
        }
        boolean partition=sum==total.count() && union.size()==new HashSet<>(union).size() && digest(union).equals(digest(total.ids()));
        OrderQueryMain.emit("REPORT_TOTAL",q.key(),Integer.toString(labels.size()),Long.toString(total.count()),
                Integer.toString(total.ids().size()),digest(total.ids()),Boolean.toString(partition));
    }
}
