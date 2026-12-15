"""Tests for setting up Spain fuel prices (Geoportal Gasolineras)."""

from datetime import timedelta
from unittest.mock import AsyncMock

from aioprecioscarburantes import FuelType, PreciosCarburantesConnectionError, Station
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
)

from custom_components.geoportal_gasolineras.const import (
    CONF_MUNICIPALITY_ID,
    CONF_STATION_ID,
    DOMAIN,
    SCAN_INTERVAL,
    SUBENTRY_TYPE_STATION,
)

from .conftest import load_station


def _fail_station(mock_client: AsyncMock, failing: str) -> None:
    """Make one station fail to fetch; the others still answer."""

    async def station_by_id(station_id: str) -> Station:
        if station_id == failing:
            raise PreciosCarburantesConnectionError
        return load_station(station_id)

    mock_client.get_station_by_id.side_effect = station_by_id


async def test_setup_and_unload(
    hass: HomeAssistant, mock_client: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    """Test one request per station and one per zone."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert sorted(c.args[0] for c in mock_client.get_station_by_id.call_args_list) == [
        "7370",
        "9683",
    ]
    mock_client.get_stations.assert_called_once_with("41", "6139", FuelType.DIESEL_A)

    await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_retry_when_all_fail(
    hass: HomeAssistant, mock_client: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    """Test setup is retried when nothing can be fetched."""
    mock_client.get_stations.side_effect = PreciosCarburantesConnectionError
    mock_client.get_station_by_id.side_effect = PreciosCarburantesConnectionError
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_partial_failure(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test a station that cannot be fetched does not stop the others."""
    _fail_station(mock_client, "9683")
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.repsol_la_roda_de_andalucia_diesel_a")
    assert hass.states.get("sensor.cooperativa_la_roda_de_andalucia_diesel_a") is None
    assert (
        hass.states.get("binary_sensor.cooperativa_la_roda_de_andalucia_open") is None
    )

    # It comes back: all its entities are added
    _fail_station(mock_client, "")
    await mock_config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.cooperativa_la_roda_de_andalucia_diesel_a")
    assert (
        hass.states.get("binary_sensor.cooperativa_la_roda_de_andalucia_open").state
        == "on"
    )


async def test_reload_on_new_station(
    hass: HomeAssistant, mock_client: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    """Test adding a station reloads the entry and creates its entities."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    hass.config_entries.async_add_subentry(
        mock_config_entry,
        ConfigSubentry(
            subentry_type=SUBENTRY_TYPE_STATION,
            title="Shell La Roda de Andalucía",
            unique_id="6440",
            data={CONF_MUNICIPALITY_ID: "6139", CONF_STATION_ID: "6440"},
        ),
    )
    await hass.async_block_till_done()
    assert (
        hass.states.get("sensor.shell_la_roda_de_andalucia_diesel_a").state == "1.885"
    )
    assert (
        hass.states.get("binary_sensor.shell_la_roda_de_andalucia_open").state == "on"
    )


async def test_outage_logged_once(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test an outage keeps the prices for 3 hours, retrying every 5 minutes.

    The outage and the recovery are logged once each.
    """
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    coordinator = mock_config_entry.runtime_data
    station_by_id = mock_client.get_station_by_id.side_effect
    stations = mock_client.get_stations.side_effect
    repsol = "sensor.repsol_la_roda_de_andalucia_diesel_a"

    mock_client.get_station_by_id.side_effect = PreciosCarburantesConnectionError
    mock_client.get_stations.side_effect = PreciosCarburantesConnectionError
    for _ in range(2):
        freezer.tick(timedelta(minutes=5))
        await coordinator.async_refresh()
        await hass.async_block_till_done()
    assert caplog.text.count("The Geoportal cannot be reached") == 1
    assert hass.states.get(repsol).state == "1.705"
    assert coordinator.update_interval == timedelta(minutes=5)

    # After 3 hours the prices are too old
    freezer.tick(timedelta(hours=3))
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(repsol).state == "unavailable"

    mock_client.get_station_by_id.side_effect = station_by_id
    mock_client.get_stations.side_effect = stations
    await mock_config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert "The Geoportal can be reached again" in caplog.text
    assert coordinator.update_interval == SCAN_INTERVAL
    assert (
        hass.states.get("sensor.repsol_la_roda_de_andalucia_diesel_a").state == "1.705"
    )


async def test_remove_updated_at_sensors(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Test the "Prices updated" sensors of older versions are deleted."""
    mock_config_entry.add_to_hass(hass)
    old = entity_registry.async_get_or_create(
        "sensor", DOMAIN, "7370_updated_at", config_entry=mock_config_entry
    )
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    assert entity_registry.async_get(old.entity_id) is None
    assert entity_registry.async_get("sensor.repsol_la_roda_de_andalucia_diesel_a")


@pytest.mark.parametrize("method", ["get_station_by_id", "get_stations"])
async def test_unexpected_error(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    method: str,
) -> None:
    """Test an unexpected error is not taken for a missing station or zone."""
    getattr(mock_client, method).side_effect = ValueError
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
