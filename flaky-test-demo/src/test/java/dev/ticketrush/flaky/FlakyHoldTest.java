package dev.ticketrush.flaky;

import dev.ticketrush.Api;
import org.testng.annotations.BeforeMethod;
import org.testng.annotations.Test;

/** The server runs with HOLD_SECONDS=2. */
public class FlakyHoldTest {

    @BeforeMethod
    public void freshData() {
        Api.reset();
    }

    @Test
    public void expiredHoldFreesTheSeat() throws InterruptedException {
        Api.reserve("B-7", "fan-1").then().statusCode(201);
        Thread.sleep(1800);   // the hold is 2 seconds, so "about that"
        Api.reserve("B-7", "fan-2").then().statusCode(201);
    }
}
