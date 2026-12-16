"""Pure-logic tests: URL parsing and sensor classification."""

import pytest

from custom_components.digital_lifeline.client import (
    LifelineAuthError,
    LifelineConnectionError,
    LifelineDisabledError,
    LifelineRequestError,
    parse_webhook_url,
    raise_for_status,
)
from custom_components.digital_lifeline.discovery import classify, flatten


def test_parse_webhook_url_ok():
    base, hh = parse_webhook_url("https://my.example.com/api/public/webhooks/ha-integration/?household=abc-123")
    assert base == "https://my.example.com/api/public/webhooks/ha-integration"
    assert hh == "abc-123"


@pytest.mark.parametrize(
    "bad",
    ["", "not a url", "ftp://x/y?household=1", "https://x/api?nohousehold=1", "https:///path?household=1"],
)
def test_parse_webhook_url_invalid(bad):
    with pytest.raises(ValueError):
        parse_webhook_url(bad)


@pytest.mark.parametrize(
    ("entity_id", "device_class", "name", "expected"),
    [
        ("binary_sensor.kitchen_smoke", "smoke", "Kitchen smoke", "rookmelder"),
        ("binary_sensor.hall_co", "carbon_monoxide", None, "rookmelder"),
        ("binary_sensor.cellar_leak", "moisture", None, "waterlek"),
        ("binary_sensor.bedroom_fall_detected", None, "Bedroom fall detected", "val_detectie"),
        ("binary_sensor.valdetectie_slaapkamer", None, "Valdetectie slaapkamer", "val_detectie"),
        ("event.panic_button_action", None, "Panic button", "noodknop"),
        ("binary_sensor.noodknop_woonkamer", None, None, "noodknop"),
        ("binary_sensor.front_door", "door", "Front door", None),
        ("binary_sensor.valve_state", None, "Valve", None),
        ("sensor.temperature", "temperature", None, None),
    ],
)
def test_classify(entity_id, device_class, name, expected):
    assert classify(entity_id, device_class, name) == expected


def test_flatten_first_category_wins():
    flat = flatten({"val_detectie": ["binary_sensor.a"], "noodknop": ["binary_sensor.a", "event.b"]})
    assert flat == {"binary_sensor.a": "val_detectie", "event.b": "noodknop"}


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        # The portal itself rejected the token.
        (401, {"error": "Unauthorized"}, LifelineAuthError),
        (403, {"error": "forbidden"}, LifelineAuthError),
        (403, {"error": "integration_disabled"}, LifelineDisabledError),
        # Something in front of the portal answered (HTML block page): keep retrying.
        (403, {}, LifelineConnectionError),
        (401, {}, LifelineConnectionError),
        (403, "<!doctype html>", LifelineConnectionError),
        (500, {}, LifelineConnectionError),
        (429, {"error": "slow down"}, LifelineConnectionError),
        (400, {"error": "Invalid JSON"}, LifelineRequestError),
    ],
)
def test_raise_for_status_errors(status, body, expected):
    with pytest.raises(expected):
        raise_for_status(status, body)


@pytest.mark.parametrize("status", [200, 201, 204])
def test_raise_for_status_ok(status):
    raise_for_status(status, {})
