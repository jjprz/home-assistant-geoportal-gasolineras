"""Fixtures for the Spain fuel prices (Geoportal Gasolineras) tests."""

from collections.abc import Generator
from unittest.mock import AsyncMock, patch

from aioprecioscarburantes import (
    FuelType,
    Municipality,
    NearbyPrice,
    Province,
    Station,
)
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    load_json_array_fixture,
    load_json_object_fixture,
)

from custom_components.geoportal_gasolineras.const import (
    CONF_FUEL,
    CONF_MUNICIPALITY_ID,
    CONF_PROVINCE_ID,
    CONF_SHOW_ON_MAP,
    CONF_STATION_ID,
    DOMAIN,
    SUBENTRY_TYPE_STATION,
    SUBENTRY_TYPE_ZONE,
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load the integration from custom_components."""


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return the entry with a station from the list and one added by code."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Spain fuel prices",
        data={},
        subentries_data=[
            ConfigSubentryData(
                subentry_type=SUBENTRY_TYPE_STATION,
                title="Repsol La Roda de Andalucía",
                unique_id="7370",
                data={
                    CONF_PROVINCE_ID: "41",
                    CONF_MUNICIPALITY_ID: "6139",
                    CONF_STATION_ID: "7370",
                    CONF_SHOW_ON_MAP: True,
                },
            ),
            ConfigSubentryData(
                subentry_type=SUBENTRY_TYPE_STATION,
                title="Cooperativa La Roda de Andalucía",
                unique_id="9683",
                data={CONF_STATION_ID: "9683", CONF_SHOW_ON_MAP: False},
            ),
            ConfigSubentryData(
                subentry_type=SUBENTRY_TYPE_ZONE,
                title="Gasoleo A – La Roda de Andalucía",
                unique_id="6139_diesel_a",
                data={
                    CONF_PROVINCE_ID: "41",
                    CONF_MUNICIPALITY_ID: "6139",
                    CONF_FUEL: "diesel_a",
                },
            ),
        ],
    )


@pytest.fixture
def mock_setup_entry() -> Generator[AsyncMock]:
    """Do not set up the entry in config flow tests."""
    with patch(
        "custom_components.geoportal_gasolineras.async_setup_entry",
        return_value=None,
    ) as mock:
        yield mock


def load_station(station_id: str) -> Station:
    """Return a station page from the fixtures."""
    name = (
        "geoportal_estacion.json"
        if station_id == "9683"
        else (f"geoportal_estacion_{station_id}.json")
    )
    return Station.from_geoportal(load_json_object_fixture(name))


def load_search(fuel: FuelType | None = None) -> list[Station]:
    """Return the stations of La Roda de Andalucía, with a fuel's price or none."""
    name = (
        "geoportal_busqueda.json"
        if fuel is None
        else "geoportal_busqueda_producto.json"
    )
    return [
        Station.from_search(
            item,
            province_id="41",
            municipality_id="6139",
            fuel=FuelType.DIESEL_A if fuel else None,
        )
        for item in load_json_object_fixture(name)["estaciones"]
    ]


# Diesel A within 5 km of the Repsol of La Roda de Andalucía
NEARBY = [
    NearbyPrice("7370", 1.705, 37.214444, -4.777056, 0),
    NearbyPrice("6440", 1.885, 37.19775, -4.796694, 2.54),
]


@pytest.fixture
def mock_client() -> Generator[AsyncMock]:
    """Mock the API client."""
    with (
        patch(
            "custom_components.geoportal_gasolineras.coordinator.PreciosCarburantes",
            autospec=True,
        ) as client_class,
        patch(
            "custom_components.geoportal_gasolineras.config_flow.PreciosCarburantes",
            new=client_class,
        ),
    ):
        client = client_class.return_value
        client.get_provinces.return_value = [
            Province.from_geoportal(item)
            for item in load_json_object_fixture("geoportal_provincias.json")[
                "provincias"
            ]
        ]
        client.get_municipalities.return_value = [
            Municipality.from_geoportal(item, "41")
            for item in load_json_array_fixture("geoportal_municipios.json")
        ]

        async def get_stations(
            province_id: str,
            municipality_id: str | None = None,
            fuel: FuelType | None = None,
        ) -> list[Station]:
            return load_search(fuel)

        client.get_stations.side_effect = get_stations

        async def get_station_by_id(station_id: str) -> Station:
            return load_station(station_id)

        client.get_station_by_id.side_effect = get_station_by_id
        client.get_prices_nearby.return_value = NEARBY
        yield client


@pytest.fixture(autouse=True)
def frozen_time(freezer: FrozenDateTimeFactory) -> None:
    """Thursday 26 November 2026 at noon, Spanish time."""
    freezer.move_to("2026-11-26 11:00:00+00:00")


@pytest.fixture(autouse=True)
async def home(hass: HomeAssistant) -> None:
    """Put home at the Repsol station (public data)."""
    await hass.config.async_update(
        latitude=37.214444, longitude=-4.777056, time_zone="Europe/Madrid"
    )
