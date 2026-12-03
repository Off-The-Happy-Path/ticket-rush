package dev.ticketrush.fixed;

import dev.ticketrush.Api;
import org.testng.annotations.Test;

import java.time.Duration;
import java.time.Instant;

import static org.testng.Assert.fail;

public class PolledHoldTest extends ResetOnce {

    @Test
    public void expiredHoldFreesTheSeat() throws InterruptedException {
        String seat = ownSeat();
        Api.reserve(seat, "fan-1").then().statusCode(201);
        waitUntilFree(seat, Duration.ofSeconds(5));   // hold is 2 s; give up after 5 s
        Api.reserve(seat, "fan-2").then().statusCode(201);
    }

    /** Waits for the real condition, checking every 100 ms, instead of guessing a sleep. */
    private static void waitUntilFree(String seat, Duration limit) throws InterruptedException {
        Instant deadline = Instant.now().plus(limit);
        while (!Api.isAvailable(seat)) {
            if (Instant.now().isAfter(deadline)) {
                fail("seat " + seat + " still not free after " + limit);
            }
            Thread.sleep(100);
        }
    }
}
