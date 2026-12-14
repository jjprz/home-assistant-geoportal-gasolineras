"""Tests for Spain fuel prices (Geoportal Gasolineras) diagnostics."""

from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator


async def test_diagnostics(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test diagnostics hold the entry and the fetched data."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    diagnostics = await get_diagnostics_for_config_entry(
        hass, hass_client, mock_config_entry
    )
    assert diagnostics["entry"]["domain"] == "geoportal_gasolineras"
    assert len(diagnostics["entry"]["subentries"]) == 3
    data = diagnostics["data"]
    assert set(data["stations"]) == {"7370", "9683"}
    assert data["stations"]["7370"]["brand"] == "REPSOL"
    assert data["stations"]["7370"]["prices"]["Gasoleo A"] == 1.705
    assert data["stations"]["9683"]["sale_type"] == "R"
    # Zones only keep the stations selling to the public
    zone = next(iter(data["zones"].values()))["Gasoleo A"]
    assert sorted(zone["prices"]) == ["6440", "7370"]
    assert zone["cheapest"]["id"] == "7370"
