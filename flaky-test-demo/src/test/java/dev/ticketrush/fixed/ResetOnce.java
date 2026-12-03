package dev.ticketrush.fixed;

import dev.ticketrush.Api;
import org.testng.annotations.BeforeSuite;

import java.util.concurrent.atomic.AtomicInteger;

/** Fix for shared data: one reset before the whole suite, then every test takes its own seat. */
public abstract class ResetOnce {
    private static final AtomicInteger NEXT = new AtomicInteger();

    @BeforeSuite
    public void freshDataOnce() {
        Api.reset();
    }

    protected static String ownSeat() {
        return "C-" + NEXT.incrementAndGet();
    }
}
