"""Tests for the Spain fuel prices (Geoportal Gasolineras) sensors."""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import AsyncMock, patch

from aioprecioscarburantes import FuelType, PreciosCarburantesConnectionError, Station
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import CONF_NAME, STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
)

from custom_components.geoportal_gasolineras.const import (
    CONF_DISCOUNT_CENTS,
    CONF_DISCOUNT_PERCENT,
    CONF_FUELS,
    CONF_MAP_FUEL,
    CONF_SHOW_ON_MAP,
)

from .conftest import load_station

REPSOL_DIESEL = "sensor.repsol_la_roda_de_andalucia_diesel_a"
REPSOL_E5 = "sensor.repsol_la_roda_de_andalucia_gasoline_95_e5"
COOPERATIVA_DIESEL_B = "sensor.cooperativa_la_roda_de_andalucia_diesel_b"
ZONE = "sensor.gasoleo_a_la_roda_de_andalucia"


EXPECTED = {
    Platform.SENSOR: {
        "sensor.cooperativa_la_roda_de_andalucia_diesel_a": ("1.802", "€/L"),
        "sensor.cooperativa_la_roda_de_andalucia_diesel_b": ("1.477", "€/L"),
        "sensor.repsol_la_roda_de_andalucia_diesel_a": ("1.705", "€/L"),
        "sensor.repsol_la_roda_de_andalucia_premium_diesel": ("1.755", "€/L"),
        "sensor.repsol_la_roda_de_andalucia_gasoline_95_e5": ("1.499", "€/L"),
        "sensor.gasoleo_a_la_roda_de_andalucia_lowest_price": ("1.705", "€/L"),
        "sensor.gasoleo_a_la_roda_de_andalucia_average_price": ("1.795", "€/L"),
        "sensor.gasoleo_a_la_roda_de_andalucia_cheapest_station": (None, None),
    },
    Platform.BINARY_SENSOR: {
        "binary_sensor.cooperativa_la_roda_de_andalucia_open": ("on", None),
        "binary_sensor.repsol_la_roda_de_andalucia_open": ("on", None),
    },
}


@pytest.mark.parametrize("platform", [Platform.SENSOR, Platform.BINARY_SENSOR])
async def test_entities(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    platform: Platform,
) -> None:
    """Test the entities of the stations and the zone, with states and units."""
    mock_config_entry.add_to_hass(hass)
    with patch("custom_components.geoportal_gasolineras.PLATFORMS", [platform]):
        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()
    entries = er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )
    assert {entry.entity_id for entry in entries} == set(EXPECTED[platform])
    for entity_id, (value, unit) in EXPECTED[platform].items():
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        if value is not None:
            assert state.state == value, entity_id
        assert state.attributes.get("unit_of_measurement") == unit, entity_id
        entry = entity_registry.async_get(entity_id)
        assert entry is not None
        assert entry.config_subentry_id is not None
    # Every entity belongs to its station or zone device
    devices = {entry.device_id for entry in entries}
    assert len(devices) == (3 if platform is Platform.SENSOR else 2)


async def _tick(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_zone(
    hass: HomeAssistant, mock_client: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    """Test the lowest price, average and cheapest station of a zone."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    # The cooperative sells cheaper, but only to its members: left out
    assert hass.states.get(f"{ZONE}_lowest_price").state == "1.705"
    assert hass.states.get(f"{ZONE}_average_price").state == "1.795"
    cheapest = hass.states.get(f"{ZONE}_cheapest_station")
    assert cheapest.state == "Repsol – Carretera Malaga, Granada, Sevilla Km. 124,90"
    assert cheapest.attributes["station_id"] == "7370"
    assert cheapest.attributes["stations"] == 2


async def test_updates(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test dropped fuels, new fuels, missing stations and errors."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(REPSOL_DIESEL).state == "1.705"

    # Nobody sells diesel A any more and the Repsol starts selling LPG
    async def station_by_id(station_id: str) -> Station:
        station = load_station(station_id)
        prices = {k: v for k, v in station.prices.items() if k is not FuelType.DIESEL_A}
        prices[FuelType.LPG] = 0.999
        return replace(station, prices=prices)

    mock_client.get_station_by_id.side_effect = station_by_id
    mock_client.get_stations.side_effect = None
    mock_client.get_stations.return_value = []
    await _tick(hass, mock_config_entry)
    assert hass.states.get(REPSOL_DIESEL).state == STATE_UNAVAILABLE
    assert hass.states.get(f"{ZONE}_lowest_price").state == STATE_UNAVAILABLE
    assert hass.states.get(REPSOL_E5).state == "1.499"
    assert hass.states.get("sensor.repsol_la_roda_de_andalucia_lpg").state == "0.999"

    # The cooperative cannot be fetched: its last prices are kept for 3 hours
    async def cooperative_fails(station_id: str) -> Station:
        if station_id == "9683":
            raise PreciosCarburantesConnectionError
        return await station_by_id(station_id)

    mock_client.get_station_by_id.side_effect = cooperative_fails
    await _tick(hass, mock_config_entry)
    assert hass.states.get(COOPERATIVA_DIESEL_B).state == "1.477"
    freezer.tick(timedelta(hours=3))
    await _tick(hass, mock_config_entry)
    assert hass.states.get(COOPERATIVA_DIESEL_B).state == STATE_UNAVAILABLE
    assert hass.states.get(REPSOL_E5).state == "1.499"

    # Nothing can be fetched, and the last prices are too old
    mock_client.get_station_by_id.side_effect = PreciosCarburantesConnectionError
    mock_client.get_stations.side_effect = PreciosCarburantesConnectionError
    freezer.tick(timedelta(hours=3))
    await _tick(hass, mock_config_entry)
    assert hass.states.get(REPSOL_E5).state == STATE_UNAVAILABLE


async def test_discount(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Test the discounted prices appear with a discount and go without it."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    subentry = next(
        s for s in mock_config_entry.subentries.values() if s.unique_id == "7370"
    )
    discounted = f"{REPSOL_DIESEL}_with_discount"
    assert hass.states.get(discounted) is None

    # 2 % and then 10 cents: 1.705 * 0.98 - 0.10 = 1.5709
    result = await mock_config_entry.start_subentry_reconfigure_flow(
        hass, subentry.subentry_id
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {
            CONF_NAME: subentry.title,
            CONF_SHOW_ON_MAP: True,
            CONF_DISCOUNT_CENTS: 10,
            CONF_DISCOUNT_PERCENT: 2,
        },
    )
    await hass.async_block_till_done()
    state = hass.states.get(discounted)
    assert state.state == "1.571"
    assert state.attributes["unit_of_measurement"] == "€/L"
    assert "latitude" not in state.attributes
    assert hass.states.get(REPSOL_DIESEL).state == "1.705"
    assert (
        hass.states.get(
            "sensor.cooperativa_la_roda_de_andalucia_diesel_a_with_discount"
        )
        is None
    )

    # Without a discount the sensors are deleted
    result = await mock_config_entry.start_subentry_reconfigure_flow(
        hass, subentry.subentry_id
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {CONF_NAME: subentry.title, CONF_SHOW_ON_MAP: True, CONF_DISCOUNT_CENTS: 0},
    )
    await hass.async_block_till_done()
    assert entity_registry.async_get(discounted) is None
    assert (
        CONF_DISCOUNT_CENTS
        not in mock_config_entry.subentries[subentry.subentry_id].data
    )


async def test_no_discount_on_adblue(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Test AdBlue keeps its price: discounts are for fuels."""

    async def station_by_id(station_id: str) -> Station:
        station = load_station(station_id)
        return replace(station, prices={**station.prices, FuelType.ADBLUE: 0.89})

    mock_client.get_station_by_id.side_effect = station_by_id
    subentry = next(
        s for s in mock_config_entry.subentries.values() if s.unique_id == "7370"
    )
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_subentry(
        mock_config_entry, subentry, data={**subentry.data, CONF_DISCOUNT_CENTS: 10}
    )
    # Created by version 1.3.0
    old = entity_registry.async_get_or_create(
        "sensor",
        "geoportal_gasolineras",
        "7370_adblue_discounted",
        config_entry=mock_config_entry,
        config_subentry_id=subentry.subentry_id,
    )
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert entity_registry.async_get(old.entity_id) is None
    assert hass.states.get("sensor.repsol_la_roda_de_andalucia_adblue").state == "0.89"
    assert hass.states.get(f"{REPSOL_DIESEL}_with_discount").state == "1.605"

    response = await hass.services.async_call(
        "geoportal_gasolineras", "get_prices", {}, blocking=True, return_response=True
    )
    repsol = response["stations"][0]  # type: ignore[index]
    assert "adblue" in repsol["prices"]
    assert "adblue" not in repsol["discounted_prices"]
    response = await hass.services.async_call(
        "geoportal_gasolineras",
        "get_prices",
        {"fuel": "adblue"},
        blocking=True,
        return_response=True,
    )
    assert "discounted_price" not in response["stations"][0]  # type: ignore[index]


async def test_choose_fuels(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Test only the chosen fuels of a station have sensors."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    subentry = next(
        s for s in mock_config_entry.subentries.values() if s.unique_id == "7370"
    )
    premium = "sensor.repsol_la_roda_de_andalucia_premium_diesel"

    async def reconfigure(fuels: list[str]) -> dict:
        result = await mock_config_entry.start_subentry_reconfigure_flow(
            hass, subentry.subentry_id
        )
        options = result["data_schema"].schema[CONF_FUELS].config["options"]
        assert options == ["diesel_a", "diesel_premium", "gasoline_95_e5"]
        return await hass.config_entries.subentries.async_configure(
            result["flow_id"],
            {
                CONF_NAME: subentry.title,
                CONF_SHOW_ON_MAP: True,
                CONF_FUELS: fuels,
                CONF_DISCOUNT_CENTS: 10,
            },
        )

    result = await reconfigure([])
    assert result["errors"] == {CONF_FUELS: "no_fuel"}

    await reconfigure(["diesel_a"])
    await hass.async_block_till_done()
    data = mock_config_entry.subentries[subentry.subentry_id].data
    assert data[CONF_FUELS] == ["diesel_a"]
    assert hass.states.get(REPSOL_DIESEL).state == "1.705"
    assert hass.states.get(f"{REPSOL_DIESEL}_with_discount")
    assert entity_registry.async_get(premium) is None
    assert entity_registry.async_get(REPSOL_E5) is None

    response = await hass.services.async_call(
        "geoportal_gasolineras", "get_prices", {}, blocking=True, return_response=True
    )
    assert response["stations"][0]["prices"] == {"diesel_a": 1.705}  # type: ignore[index]
    response = await hass.services.async_call(
        "geoportal_gasolineras",
        "get_prices",
        {"fuel": "gasoline_95_e5"},
        blocking=True,
        return_response=True,
    )
    assert response["stations"] == []  # type: ignore[index]

    # All of them again: nothing stored, so new fuels are followed too
    await reconfigure(["diesel_a", "diesel_premium", "gasoline_95_e5"])
    await hass.async_block_till_done()
    assert CONF_FUELS not in mock_config_entry.subentries[subentry.subentry_id].data
    assert hass.states.get(premium).state == "1.755"


async def test_choose_fuels_while_reloading(
    hass: HomeAssistant, mock_client: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    """Test the fuels are asked to the Geoportal when the entry is not loaded."""
    mock_config_entry.add_to_hass(hass)
    subentry = next(
        s for s in mock_config_entry.subentries.values() if s.unique_id == "7370"
    )
    result = await mock_config_entry.start_subentry_reconfigure_flow(
        hass, subentry.subentry_id
    )
    options = result["data_schema"].schema[CONF_FUELS].config["options"]
    assert options == ["diesel_a", "diesel_premium", "gasoline_95_e5"]

    mock_client.get_station_by_id.side_effect = PreciosCarburantesConnectionError
    result = await mock_config_entry.start_subentry_reconfigure_flow(
        hass, subentry.subentry_id
    )
    assert result["type"] == "abort"
    assert result["reason"] == "cannot_connect"


async def test_one_marker_per_station(
    hass: HomeAssistant, mock_client: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    """Test only one price sensor of a station has its location."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    premium = "sensor.repsol_la_roda_de_andalucia_premium_diesel"

    def located() -> list[str]:
        return [
            entity_id
            for entity_id in (REPSOL_DIESEL, premium, REPSOL_E5)
            if "latitude" in hass.states.get(entity_id).attributes
        ]

    # The first fuel by default
    assert located() == [REPSOL_DIESEL]

    subentry = next(
        s for s in mock_config_entry.subentries.values() if s.unique_id == "7370"
    )
    result = await mock_config_entry.start_subentry_reconfigure_flow(
        hass, subentry.subentry_id
    )
    await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {
            CONF_NAME: subentry.title,
            CONF_SHOW_ON_MAP: True,
            CONF_MAP_FUEL: "diesel_premium",
            CONF_FUELS: ["diesel_a", "diesel_premium", "gasoline_95_e5"],
        },
    )
    await hass.async_block_till_done()
    assert located() == [premium]

    # The chosen fuel is no longer followed: back to the first one
    result = await mock_config_entry.start_subentry_reconfigure_flow(
        hass, subentry.subentry_id
    )
    await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {
            CONF_NAME: subentry.title,
            CONF_SHOW_ON_MAP: True,
            CONF_MAP_FUEL: "diesel_premium",
            CONF_FUELS: ["diesel_a", "gasoline_95_e5"],
        },
    )
    await hass.async_block_till_done()
    assert CONF_MAP_FUEL not in mock_config_entry.subentries[subentry.subentry_id].data
    assert "latitude" in hass.states.get(REPSOL_DIESEL).attributes
    assert "latitude" not in hass.states.get(REPSOL_E5).attributes
