package dev.ticketrush;

import io.restassured.RestAssured;
import io.restassured.http.ContentType;
import io.restassured.response.Response;

import java.util.List;
import java.util.Map;

import static io.restassured.RestAssured.given;

/** The few ticket-rush calls the tests need. Event 1 is the small hot show (rows A-F, 20 seats each). */
public final class Api {
    private static final int HOT_SHOW = 1;

    static {
        RestAssured.baseURI = System.getProperty("api.baseUri", "http://127.0.0.1:8000");
        RestAssured.enableLoggingOfRequestAndResponseIfValidationFails();
    }

    private Api() {
    }

    /** Wipes ALL data on the server: every seat, hold and order, for every test. */
    public static void reset() {
        given().contentType(ContentType.JSON).body(Map.of())
            .post("/admin/reset").then().statusCode(200);
    }

    public static Response reserve(String seatId, String customerId) {
        return given().contentType(ContentType.JSON)
            .body(Map.of("event_id", HOT_SHOW, "seat_id", seatId, "customer_id", customerId))
            .post("/reservations");
    }

    public static Response pay(String reservationId) {
        return given().contentType(ContentType.JSON)
            .body(Map.of("reservation_id", reservationId))
            .post("/orders");
    }

    public static boolean isAvailable(String seatId) {
        List<String> free = given().queryParam("status", "available")
            .get("/events/" + HOT_SHOW + "/seats")
            .then().statusCode(200)
            .extract().path("seats.seat_id");
        return free.contains(seatId);
    }
}
