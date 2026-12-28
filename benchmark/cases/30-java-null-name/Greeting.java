import java.util.Map;

public class Greeting {
    static int nameLength(Map<String, String> user) {
        return user.get("name").length();
    }

    public static void main(String[] args) {
        System.out.println(nameLength(Map.of("id", "7")));
    }
}
