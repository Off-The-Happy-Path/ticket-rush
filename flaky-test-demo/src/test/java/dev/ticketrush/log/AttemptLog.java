package dev.ticketrush.log;

import org.testng.IInvokedMethod;
import org.testng.IInvokedMethodListener;
import org.testng.ITestResult;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * One CSV row for EVERY attempt of every test, including the ones a retry later hides.
 * Active in all suites. Options: -Dattempts.csv=path -Drun.id=7
 */
public class AttemptLog implements IInvokedMethodListener {
    private static final Path FILE = Path.of(System.getProperty("attempts.csv", "target/attempts.csv"));
    private static final String RUN = System.getProperty("run.id", "1");
    private final Map<String, Integer> attempts = new ConcurrentHashMap<>();

    @Override
    public void afterInvocation(IInvokedMethod method, ITestResult result) {
        if (!method.isTestMethod()) {
            return;
        }
        String test = result.getTestClass().getRealClass().getSimpleName() + "." + method.getTestMethod().getMethodName();
        int attempt = attempts.merge(test, 1, Integer::sum);
        Throwable error = result.getThrowable();
        String verdict = result.getStatus() == ITestResult.SUCCESS ? "PASS" : "FAIL";
        String why = error == null ? "" : String.valueOf(error.getMessage()).replaceAll("[\\s,\"]+", " ").trim();
        String started = Instant.ofEpochMilli(result.getStartMillis()).truncatedTo(ChronoUnit.MILLIS).toString();
        append(String.join(",", RUN, test, String.valueOf(attempt), verdict, started,
            String.valueOf(result.getEndMillis() - result.getStartMillis()), why));
    }

    private static synchronized void append(String row) {
        try {
            if (FILE.getParent() != null) {
                Files.createDirectories(FILE.getParent());
            }
            if (!Files.exists(FILE)) {
                Files.writeString(FILE, "run,test,attempt,result,started_utc,millis,error\n", StandardCharsets.UTF_8);
            }
            Files.writeString(FILE, row + "\n", StandardCharsets.UTF_8, StandardOpenOption.APPEND);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
