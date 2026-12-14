"""Tests for the actions of Spain fuel prices (Geoportal Gasolineras)."""

from unittest.mock import AsyncMock

from aioprecioscarburantes import PreciosCarburantesConnectionError, Station
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.geoportal_gasolineras.const import DOMAIN

from .conftest import load_station


async def test_get_prices(
    hass: HomeAssistant, mock_client: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    """Test all prices, and one fuel cheapest first."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)

    response = await hass.services.async_call(
        DOMAIN, "get_prices", {}, blocking=True, return_response=True
    )
    assert response == {
        "stations": [
            {
                "name": "Repsol La Roda de Andalucía",
                "station_id": "7370",
                "address": "Carretera Malaga, Granada, Sevilla Km. 124,90",
                "municipality": "La Roda de Andalucía",
                "open": True,
                "prices": {
                    "diesel_a": 1.705,
                    "diesel_premium": 1.755,
                    "gasoline_95_e5": 1.499,
                },
            },
            {
                "name": "Cooperativa La Roda de Andalucía",
                "station_id": "9683",
                "address": "Carretera De Pedrera Km. 2",
                "municipality": "La Roda de Andalucía",
                "open": True,
                "prices": {"diesel_a": 1.802, "diesel_b": 1.477},
            },
        ]
    }

    response = await hass.services.async_call(
        DOMAIN, "get_prices", {"fuel": "diesel_a"}, blocking=True, return_response=True
    )
    assert response is not None
    assert [(s["station_id"], s["price"]) for s in response["stations"]] == [  # type: ignore[union-attr,index]
        ("7370", 1.705),
        ("9683", 1.802),
    ]


async def test_get_prices_not_loaded(hass: HomeAssistant) -> None:
    """Test the action fails when the integration is not set up."""
    assert await async_setup_component(hass, DOMAIN, {})
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "get_prices", {}, blocking=True, return_response=True
        )


async def test_get_prices_skips_stations_without_fuel(
    hass: HomeAssistant, mock_client: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    """Test stations not selling the fuel are left out."""
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    response = await hass.services.async_call(
        DOMAIN, "get_prices", {"fuel": "diesel_b"}, blocking=True, return_response=True
    )
    assert response is not None
    assert [s["station_id"] for s in response["stations"]] == ["9683"]  # type: ignore[union-attr,index]


async def test_get_prices_with_discount(
    hass: HomeAssistant, mock_client: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    """Test discounted prices are returned and used to sort."""
    subentry = next(
        s for s in mock_config_entry.subentries.values() if s.unique_id == "9683"
    )
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_subentry(
        mock_config_entry, subentry, data={**subentry.data, "discount_cents": 20}
    )
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    response = await hass.services.async_call(
        DOMAIN, "get_prices", {}, blocking=True, return_response=True
    )
    cooperative = response["stations"][1]  # type: ignore[index]
    assert cooperative["discounted_prices"] == {"diesel_a": 1.602, "diesel_b": 1.277}
    assert "discounted_prices" not in response["stations"][0]  # type: ignore[index]

    # 1.802 - 0.20 = 1.602 beats the Repsol's 1.705
    response = await hass.services.async_call(
        DOMAIN, "get_prices", {"fuel": "diesel_a"}, blocking=True, return_response=True
    )
    assert [
        (s["station_id"], s["price"], s.get("discounted_price"))
        for s in response["stations"]  # type: ignore[union-attr]
    ] == [("9683", 1.802, 1.602), ("7370", 1.705, None)]


async def test_get_prices_skips_unfetched(
    hass: HomeAssistant, mock_client: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    """Test a station that could not be fetched is left out."""

    async def station_by_id(station_id: str) -> Station:
        if station_id == "9683":
            raise PreciosCarburantesConnectionError
        return load_station(station_id)

    mock_client.get_station_by_id.side_effect = station_by_id
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    response = await hass.services.async_call(
        DOMAIN, "get_prices", {}, blocking=True, return_response=True
    )
    assert [s["station_id"] for s in response["stations"]] == ["7370"]  # type: ignore[union-attr,index]
