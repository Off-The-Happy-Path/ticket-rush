package dev.ticketrush.fixed;

import dev.ticketrush.Api;
import org.testng.annotations.Test;

public class OwnSeatTest extends ResetOnce {

    @Test
    public void fanCanHoldASeat() {
        Api.reserve(ownSeat(), "fan-hold").then().statusCode(201);
    }

    @Test
    public void fanCanBuyASeat() {
        String id = Api.reserve(ownSeat(), "fan-buy").then().statusCode(201).extract().path("id");
        Api.pay(id).then().statusCode(201);
    }
}
