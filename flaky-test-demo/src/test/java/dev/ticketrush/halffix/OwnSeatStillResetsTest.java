package dev.ticketrush.halffix;

import dev.ticketrush.Api;
import org.testng.annotations.BeforeMethod;
import org.testng.annotations.Test;

/** Half a fix: each test has its own seat, but each test still resets the whole server. */
public class OwnSeatStillResetsTest {

    @BeforeMethod
    public void freshData() {
        Api.reset();
    }

    @Test
    public void fanCanHoldASeat() {
        Api.reserve("C-1", "fan-hold").then().statusCode(201);
    }

    @Test
    public void fanCanBuyASeat() {
        String id = Api.reserve("C-2", "fan-buy").then().statusCode(201).extract().path("id");
        Api.pay(id).then().statusCode(201);
    }
}
