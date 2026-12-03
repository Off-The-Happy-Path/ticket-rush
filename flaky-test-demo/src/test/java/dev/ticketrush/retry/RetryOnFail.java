package dev.ticketrush.retry;

import org.testng.IRetryAnalyzer;
import org.testng.ITestResult;

/** "Just retry it in CI": a failed test gets up to 2 more attempts. */
public class RetryOnFail implements IRetryAnalyzer {
    private static final int MAX_RETRIES = 2;
    private int retries = 0;

    @Override
    public boolean retry(ITestResult result) {
        return retries++ < MAX_RETRIES;
    }
}
