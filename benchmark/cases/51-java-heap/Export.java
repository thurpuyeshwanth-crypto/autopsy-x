import java.util.ArrayList;
import java.util.List;

public class Export {
    static List<byte[]> load(int rows) {
        List<byte[]> all = new ArrayList<>();
        for (int i = 0; i < rows; i++) all.add(new byte[1 << 20]);
        return all;
    }
}
