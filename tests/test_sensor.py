"""Tests for the Spain fuel prices (Geoportal Gasolineras) sensors."""

from dataclasses import replace
from unittest.mock import AsyncMock, patch

from aioprecioscarburantes import FuelType, PreciosCarburantesConnectionError, Station
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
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

    # The cooperative cannot be fetched: only its entities become unavailable
    async def cooperative_fails(station_id: str) -> Station:
        if station_id == "9683":
            raise PreciosCarburantesConnectionError
        return await station_by_id(station_id)

    mock_client.get_station_by_id.side_effect = cooperative_fails
    await _tick(hass, mock_config_entry)
    assert hass.states.get(COOPERATIVA_DIESEL_B).state == STATE_UNAVAILABLE
    assert hass.states.get(REPSOL_E5).state == "1.499"

    # Nothing can be fetched
    mock_client.get_station_by_id.side_effect = PreciosCarburantesConnectionError
    mock_client.get_stations.side_effect = PreciosCarburantesConnectionError
    await _tick(hass, mock_config_entry)
    assert hass.states.get(REPSOL_E5).state == STATE_UNAVAILABLE
