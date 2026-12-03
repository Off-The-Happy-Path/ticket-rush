package dev.ticketrush.flaky;

import dev.ticketrush.Api;
import org.testng.annotations.BeforeMethod;
import org.testng.annotations.Test;

/** Both tests expect seat A-1 to be free after /admin/reset. The suite runs them in parallel. */
public class SharedSeedTest {

    @BeforeMethod
    public void freshData() {
        Api.reset();
    }

    @Test
    public void fanCanHoldASeat() {
        Api.reserve("A-1", "fan-hold").then().statusCode(201);
    }

    @Test
    public void fanCanBuyASeat() {
        String id = Api.reserve("A-1", "fan-buy").then().statusCode(201).extract().path("id");
        Api.pay(id).then().statusCode(201);
    }
}
