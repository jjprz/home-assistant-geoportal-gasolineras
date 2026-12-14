"""Tests for the zones by distance of Spain fuel prices (Geoportal Gasolineras)."""

from datetime import timedelta
from unittest.mock import AsyncMock

from aioprecioscarburantes import FuelType
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_USER, ConfigSubentry, ConfigSubentryData
from homeassistant.const import (
    CONF_ENTITY_ID,
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LONGITUDE,
    CONF_NAME,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.geoportal_gasolineras.const import (
    CONF_FUEL,
    CONF_FUELS,
    CONF_RADIUS,
    DOMAIN,
    SUBENTRY_TYPE_ZONE,
)

LA_RODA = {CONF_LATITUDE: 37.214444, CONF_LONGITUDE: -4.777056}
TRACKER = "device_tracker.phone"


@pytest.fixture
def empty_entry() -> MockConfigEntry:
    """Return an entry without stations."""
    return MockConfigEntry(domain=DOMAIN, title="Spain fuel prices", data={})


def area_entry(data: dict) -> MockConfigEntry:
    """Return an entry with a zone by distance."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Spain fuel prices",
        data={},
        subentries_data=[
            ConfigSubentryData(
                subentry_type=SUBENTRY_TYPE_ZONE,
                title="Diesel nearby",
                unique_id="area",
                data={CONF_FUEL: "diesel_a", CONF_RADIUS: 5, **data},
            )
        ],
    )


async def _add_area(
    hass: HomeAssistant, entry: MockConfigEntry, user_input: dict
) -> dict:
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_TYPE_ZONE), context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "area"}
    )
    assert result["step_id"] == "area"
    return await hass.config_entries.subentries.async_configure(
        result["flow_id"], user_input
    )


async def test_add_area_at_home(
    hass: HomeAssistant, mock_client: AsyncMock, empty_entry: MockConfigEntry
) -> None:
    """Test a zone around home is named after it, and cannot be added twice."""
    empty_entry.add_to_hass(hass)
    hass.config.latitude, hass.config.longitude = 37.214444, -4.777056
    hass.config.location_name = "Calle Mayor 1"
    hass.config.language = "es"
    result = await _add_area(
        hass, empty_entry, {CONF_FUELS: [], CONF_RADIUS: 10, CONF_LOCATION: LA_RODA}
    )
    assert result["errors"] == {CONF_FUELS: "no_fuel"}
    user_input = {CONF_FUELS: ["diesel_a"], CONF_RADIUS: 10, CONF_LOCATION: LA_RODA}
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], user_input
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    zone = next(iter(empty_entry.subentries.values()))
    assert zone.title == "Gasoleo A – 10 km – casa"
    # Rounded to about a metre
    assert zone.data == {
        CONF_FUELS: ["diesel_a"],
        CONF_RADIUS: 10,
        CONF_LATITUDE: 37.21444,
        CONF_LONGITUDE: -4.77706,
    }

    result = await _add_area(hass, empty_entry, user_input)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_add_area_elsewhere_with_name(
    hass: HomeAssistant, mock_client: AsyncMock, empty_entry: MockConfigEntry
) -> None:
    """Test a zone around another place, with a name or without one."""
    empty_entry.add_to_hass(hass)
    location = {CONF_LATITUDE: 40.4168, CONF_LONGITUDE: -3.7038}
    await _add_area(
        hass,
        empty_entry,
        {CONF_FUELS: ["lpg"], CONF_RADIUS: 5, CONF_LOCATION: location},
    )
    await _add_area(
        hass,
        empty_entry,
        {
            CONF_FUELS: ["diesel_a"],
            CONF_RADIUS: 10,
            CONF_LOCATION: location,
            CONF_NAME: " Madrid ",
        },
    )
    # And one around home in a language without a word for it
    hass.config.language = "en"
    await _add_area(
        hass,
        empty_entry,
        {
            CONF_FUELS: ["lpg"],
            CONF_RADIUS: 5,
            CONF_LOCATION: {
                CONF_LATITUDE: hass.config.latitude,
                CONF_LONGITUDE: hass.config.longitude,
            },
        },
    )
    assert sorted(z.title for z in empty_entry.subentries.values()) == [
        "Gases licuados del petróleo – 5 km",
        "Gases licuados del petróleo – 5 km – home",
        "Madrid",
    ]


async def test_add_area_following(
    hass: HomeAssistant, mock_client: AsyncMock, empty_entry: MockConfigEntry
) -> None:
    """Test a zone that follows someone keeps no place."""
    empty_entry.add_to_hass(hass)
    hass.states.async_set(TRACKER, "not_home", {"friendly_name": "Phone"})
    await _add_area(
        hass,
        empty_entry,
        {
            CONF_FUELS: ["diesel_a"],
            CONF_RADIUS: 5,
            CONF_LOCATION: LA_RODA,
            CONF_ENTITY_ID: TRACKER,
        },
    )
    zone = next(iter(empty_entry.subentries.values()))
    assert zone.title == "Gasoleo A – 5 km – Phone"
    assert zone.data == {
        CONF_FUELS: ["diesel_a"],
        CONF_RADIUS: 5,
        CONF_ENTITY_ID: TRACKER,
    }


async def test_area_sensors(hass: HomeAssistant, mock_client: AsyncMock) -> None:
    """Test the lowest, average and cheapest station within the distance."""
    entry = area_entry(LA_RODA)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    mock_client.get_prices_nearby.assert_called_once_with(
        37.214444, -4.777056, 5, FuelType.DIESEL_A
    )
    assert hass.states.get("sensor.diesel_nearby_lowest_price").state == "1.705"
    assert hass.states.get("sensor.diesel_nearby_average_price").state == "1.795"
    cheapest = hass.states.get("sensor.diesel_nearby_cheapest_station")
    assert cheapest.state == "Repsol – Carretera Malaga, Granada, Sevilla Km. 124,90"
    assert cheapest.attributes["station_id"] == "7370"
    assert cheapest.attributes["distance"] == 0
    assert cheapest.attributes["stations"] == 2

    # The cheapest station's name is asked only once
    await entry.runtime_data.async_refresh()
    assert mock_client.get_station_by_id.call_count == 1

    # Nothing within the distance
    mock_client.get_prices_nearby.return_value = []
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert (
        hass.states.get("sensor.diesel_nearby_lowest_price").state == STATE_UNAVAILABLE
    )


async def test_area_following(
    hass: HomeAssistant, mock_client: AsyncMock, freezer: FrozenDateTimeFactory
) -> None:
    """Test a zone follows someone, without updating on every small move."""
    entry = area_entry({CONF_ENTITY_ID: TRACKER})
    entry.add_to_hass(hass)
    # Not known yet: the zone is unavailable
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert (
        hass.states.get("sensor.diesel_nearby_lowest_price").state == STATE_UNAVAILABLE
    )
    mock_client.get_prices_nearby.assert_not_called()

    # Their position comes, but less than 5 minutes after the start
    hass.states.async_set(TRACKER, "not_home", LA_RODA)
    await hass.async_block_till_done(wait_background_tasks=True)
    mock_client.get_prices_nearby.assert_not_called()

    # Later, a move is followed
    freezer.tick(timedelta(minutes=6))
    hass.states.async_set(TRACKER, "not_home", {**LA_RODA, "gps_accuracy": 5})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_client.get_prices_nearby.call_count == 1
    assert hass.states.get("sensor.diesel_nearby_lowest_price").state == "1.705"

    # A small move, 6 minutes later: no update
    freezer.tick(timedelta(minutes=6))
    hass.states.async_set(
        TRACKER, "not_home", {CONF_LATITUDE: 37.2150, CONF_LONGITUDE: -4.7771}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_client.get_prices_nearby.call_count == 1

    # A move of 2 km (more than a quarter of the 5 km): updated
    hass.states.async_set(
        TRACKER, "not_home", {CONF_LATITUDE: 37.2330, CONF_LONGITUDE: -4.7771}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_client.get_prices_nearby.call_count == 2

    # Another entity changing is ignored
    freezer.tick(timedelta(minutes=6))
    hass.states.async_set("device_tracker.other", "home", LA_RODA)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_client.get_prices_nearby.call_count == 2

    # Someone without a position
    hass.states.async_set(TRACKER, "unknown", {})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_client.get_prices_nearby.call_count == 2


async def test_area_following_two(
    hass: HomeAssistant, mock_client: AsyncMock, freezer: FrozenDateTimeFactory
) -> None:
    """Test each zone follows its own entity."""
    entry = area_entry({CONF_ENTITY_ID: TRACKER})
    entry.add_to_hass(hass)
    hass.config_entries.async_add_subentry(
        entry,
        ConfigSubentry(
            subentry_type=SUBENTRY_TYPE_ZONE,
            title="Diesel near the car",
            unique_id="area_car",
            data={CONF_FUEL: "diesel_a", CONF_RADIUS: 5, CONF_ENTITY_ID: "person.car"},
        ),
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=6))
    hass.states.async_set("person.car", "not_home", LA_RODA)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_client.get_prices_nearby.call_count == 1
    assert hass.states.get("sensor.diesel_near_the_car_lowest_price").state == "1.705"
