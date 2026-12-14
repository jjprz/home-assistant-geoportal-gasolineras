"""Tests for zones with several fuels of Spain fuel prices (Geoportal Gasolineras)."""

from unittest.mock import AsyncMock

from aioprecioscarburantes import FuelType, Station
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.geoportal_gasolineras.const import (
    CONF_FUEL,
    CONF_FUELS,
    CONF_MUNICIPALITY_ID,
    CONF_PROVINCE_ID,
    CONF_RADIUS,
    DOMAIN,
    SUBENTRY_TYPE_ZONE,
)

from .conftest import load_search

ZONE = "sensor.gasoleo_a_la_roda_de_andalucia"


def _zone(entry: MockConfigEntry):
    return next(
        s for s in entry.subentries.values() if s.subentry_type == SUBENTRY_TYPE_ZONE
    )


async def _search(
    province_id: str, municipality_id: str | None = None, fuel: FuelType | None = None
) -> list[Station]:
    """Stations selling diesel A at 1.705/1.885 and premium diesel at 1.755."""
    stations = load_search(FuelType.DIESEL_A)
    if fuel is FuelType.DIESEL_PREMIUM:
        return [
            Station(**{**_fields(s), "prices": {fuel: 1.755}})
            for s in stations
            if s.id == "7370"
        ]
    return stations


def _fields(station: Station) -> dict:
    return {name: getattr(station, name) for name in station.__slots__}


async def test_add_zone_with_two_fuels(
    hass: HomeAssistant, mock_client: AsyncMock
) -> None:
    """Test a zone with two fuels gets sensors named after each."""
    mock_client.get_stations.side_effect = _search
    entry = MockConfigEntry(domain=DOMAIN, title="Spain fuel prices", data={})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_TYPE_ZONE), context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "province"}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_PROVINCE_ID: "41"}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_MUNICIPALITY_ID: "6139"}
    )
    # At least one fuel
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_FUELS: []}
    )
    assert result["errors"] == {CONF_FUELS: "no_fuel"}
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_FUELS: ["diesel_premium", "diesel_a"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    zone = _zone(entry)
    assert zone.title == "La Roda de Andalucía"
    # In the order of the list
    assert zone.data[CONF_FUELS] == ["diesel_a", "diesel_premium"]
    await hass.async_block_till_done()

    lowest = hass.states.get("sensor.la_roda_de_andalucia_lowest_price_of_gasoleo_a")
    assert lowest.state == "1.705"
    assert lowest.name == "La Roda de Andalucía Lowest price of Gasoleo A"
    premium = hass.states.get(
        "sensor.la_roda_de_andalucia_lowest_price_of_gasoleo_premium"
    )
    assert premium.state == "1.755"


async def test_old_zone_keeps_its_entities(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Test a zone made with one fuel keeps its entities when a fuel is added."""
    mock_client.get_stations.side_effect = _search
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    zone = _zone(mock_config_entry)
    assert zone.data[CONF_FUEL] == "diesel_a"
    assert CONF_FUELS not in zone.data
    old_id = entity_registry.async_get(f"{ZONE}_lowest_price").unique_id

    result = await mock_config_entry.start_subentry_reconfigure_flow(
        hass, zone.subentry_id
    )
    assert result["step_id"] == "reconfigure"
    # No distance to change in a zone of a municipality
    assert CONF_RADIUS not in result["data_schema"].schema
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_NAME: zone.title, CONF_FUELS: []}
    )
    assert result["errors"] == {CONF_FUELS: "no_fuel"}
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {CONF_NAME: " ", CONF_FUELS: ["diesel_a", "diesel_premium"]},
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()

    assert entity_registry.async_get(f"{ZONE}_lowest_price").unique_id == old_id
    assert hass.states.get(f"{ZONE}_lowest_price").state == "1.705"
    # The new fuel has its name in its sensors
    premium = entity_registry.async_get_entity_id(
        "sensor",
        DOMAIN,
        f"zone_{zone.unique_id}_diesel_premium_lowest_price",
    )
    assert hass.states.get(premium).state == "1.755"
    assert mock_config_entry.subentries[zone.subentry_id].title == zone.title


async def test_reconfigure_area(hass: HomeAssistant, mock_client: AsyncMock) -> None:
    """Test the distance of a zone by distance can be changed."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Spain fuel prices",
        data={},
        subentries_data=[
            {
                "subentry_type": SUBENTRY_TYPE_ZONE,
                "title": "Near",
                "unique_id": "area",
                "data": {
                    CONF_FUELS: ["diesel_a"],
                    CONF_RADIUS: 5,
                    "latitude": 37.2,
                    "longitude": -4.8,
                },
            }
        ],
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    zone = _zone(entry)
    result = await entry.start_subentry_reconfigure_flow(hass, zone.subentry_id)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {CONF_NAME: "Far", CONF_FUELS: ["diesel_a"], CONF_RADIUS: 20},
    )
    assert result["reason"] == "reconfigure_successful"
    zone = entry.subentries[zone.subentry_id]
    assert zone.title == "Far"
    assert zone.data[CONF_RADIUS] == 20
    await hass.async_block_till_done()
    mock_client.get_prices_nearby.assert_called_with(37.2, -4.8, 20, FuelType.DIESEL_A)
