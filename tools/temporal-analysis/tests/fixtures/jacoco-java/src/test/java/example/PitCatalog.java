package example;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;

import org.pitest.mutationtest.engine.gregor.MethodMutatorFactory;
import org.pitest.mutationtest.engine.gregor.config.Mutator;

/** Exports PIT's resolved native mutators without executing mutant tests. */
public final class PitCatalog {
    private PitCatalog() {
    }

    public static void main(String[] arguments) throws IOException {
        if (arguments.length != 1) {
            throw new IllegalArgumentException("Expected exactly one catalog output path.");
        }
        Map<String, String> familyByOperator = new TreeMap<>();
        for (MethodMutatorFactory mutator : Mutator.all()) {
            String previous = familyByOperator.putIfAbsent(
                    mutator.getGloballyUniqueId(), mutator.getName());
            if (previous != null && !previous.equals(mutator.getName())) {
                throw new IllegalStateException("PIT mutator belongs to conflicting families.");
            }
        }
        if (familyByOperator.isEmpty()) {
            throw new IllegalStateException("PIT returned no native mutators.");
        }
        StringBuilder output = new StringBuilder("{\"pit_version\":\"1.24.0\",\"operators\":[");
        boolean first = true;
        for (Map.Entry<String, String> entry : familyByOperator.entrySet()) {
            if (!first) {
                output.append(',');
            }
            output.append("{\"family\":\"").append(escape(entry.getValue()))
                    .append("\",\"operator\":\"").append(escape(entry.getKey())).append("\"}");
            first = false;
        }
        output.append("]}\n");
        Path destination = Path.of(arguments[0]);
        Files.createDirectories(destination.getParent());
        Files.writeString(destination, output.toString(), StandardCharsets.UTF_8);
    }

    private static String escape(String value) {
        return value.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
