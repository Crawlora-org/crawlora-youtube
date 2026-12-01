import java.util.List;
import java.util.Map;
import net.crawlora.bing.Client;

public class BingSearchDemo {
    public static void main(String[] args) {
        String apiKey = System.getenv("CRAWLORA_API_KEY");
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalStateException("Set CRAWLORA_API_KEY before running the demo.");
        }

        try (Client client = new Client(apiKey)) {
            Object response = client.search(Map.of("q", "open source web crawler", "count", 5));
            if (!(response instanceof Map<?, ?> envelope)
                    || !(envelope.get("data") instanceof Map<?, ?> data)
                    || !(data.get("results") instanceof List<?> results)
                    || results.isEmpty()) {
                System.out.println("No web results returned.");
                return;
            }

            for (Object result : results) {
                if (result instanceof Map<?, ?> row) {
                    System.out.printf("%s  %s  %s%n", row.get("position"), row.get("title"), row.get("url"));
                }
            }
        }
    }
}
