"""Data update coordinator for Spain fuel prices (Geoportal Gasolineras)."""

import asyncio
from dataclasses import dataclass, field
import logging
from typing import override

from aioprecioscarburantes import (
    FuelType,
    PreciosCarburantes,
    PreciosCarburantesError,
    PreciosCarburantesNotFoundError,
    SaleType,
    Station,
)
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_DISCOUNT_CENTS,
    CONF_DISCOUNT_PERCENT,
    CONF_FUEL,
    CONF_MUNICIPALITY_ID,
    CONF_PROVINCE_ID,
    CONF_STATION_ID,
    DOMAIN,
    SCAN_INTERVAL,
    SUBENTRY_TYPE_STATION,
    SUBENTRY_TYPE_ZONE,
)

_LOGGER = logging.getLogger(__name__)

# A station must be missing this many updates in a row (1.5 hours) before the
# repair issue is raised, so a hiccup of the Geoportal is not taken for a closure
MISSES_BEFORE_ISSUE = 3

type GeoportalGasolinerasConfigEntry = ConfigEntry[GeoportalGasolinerasCoordinator]


@dataclass
class GeoportalGasolinerasData:
    """Fetched stations."""

    # Configured stations by id
    stations: dict[str, Station] = field(default_factory=dict)
    # Stations of each zone selling its fuel, by zone subentry id
    zones: dict[str, list[Station]] = field(default_factory=dict)


def removed_issue_id(subentry: ConfigSubentry) -> str:
    """Return the id of the repair issue of a station that disappeared."""
    return f"station_removed_{subentry.subentry_id}"


def has_discount(subentry: ConfigSubentry) -> bool:
    """Return if a discount is set for the station."""
    return bool(
        subentry.data.get(CONF_DISCOUNT_CENTS)
        or subentry.data.get(CONF_DISCOUNT_PERCENT)
    )


def discounted_price(subentry: ConfigSubentry, price: float) -> float:
    """Apply the percentage and then the cents of the station's discount."""
    percent: float = subentry.data.get(CONF_DISCOUNT_PERCENT, 0)
    cents: float = subentry.data.get(CONF_DISCOUNT_CENTS, 0)
    return round(price * (1 - percent / 100) - cents / 100, 3)


class GeoportalGasolinerasCoordinator(DataUpdateCoordinator[GeoportalGasolinerasData]):
    """Fetch the prices of all configured fuel stations and zones."""

    config_entry: GeoportalGasolinerasConfigEntry

    def __init__(
        self, hass: HomeAssistant, config_entry: GeoportalGasolinerasConfigEntry
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = PreciosCarburantes(session=async_get_clientsession(hass))
        # If the last update failed, to log outages and recoveries once
        self._unavailable = False
        # Consecutive updates in which each station was missing, by subentry id
        self._misses: dict[str, int] = {}

    @override
    async def _async_update_data(self) -> GeoportalGasolinerasData:
        """Fetch every station and zone, all at once.

        A station or zone that cannot be fetched is left out, so only its
        entities become unavailable.
        """
        entry = self.config_entry
        stations = entry.get_subentries_of_type(SUBENTRY_TYPE_STATION)
        zones = entry.get_subentries_of_type(SUBENTRY_TYPE_ZONE)
        results = await asyncio.gather(
            *(
                self.client.get_station_by_id(subentry.data[CONF_STATION_ID])
                for subentry in stations
            ),
            *(
                self.client.get_stations(
                    zone.data[CONF_PROVINCE_ID],
                    zone.data[CONF_MUNICIPALITY_ID],
                    FuelType[zone.data[CONF_FUEL].upper()],
                )
                for zone in zones
            ),
            return_exceptions=True,
        )

        data = GeoportalGasolinerasData()
        failed = 0
        for subentry, result in zip(stations, results[: len(stations)], strict=True):
            if isinstance(result, PreciosCarburantesNotFoundError):
                self._update_removed_issue(subentry, missing=True)
            elif isinstance(result, PreciosCarburantesError):
                _LOGGER.debug("Cannot fetch %s: %s", subentry.title, result)
                failed += 1
            elif isinstance(result, BaseException):
                raise result
            else:
                data.stations[subentry.data[CONF_STATION_ID]] = result
                self._update_removed_issue(subentry, missing=False)
        for zone, result in zip(zones, results[len(stations) :], strict=True):
            if isinstance(result, PreciosCarburantesError):
                _LOGGER.debug("Cannot fetch %s: %s", zone.title, result)
                failed += 1
            elif isinstance(result, BaseException):
                raise result
            else:
                # Like the stations people can use: only public sales
                data.zones[zone.subentry_id] = [
                    station
                    for station in result
                    if station.sale_type is SaleType.PUBLIC
                ]

        if failed and failed == len(results):
            if not self._unavailable:
                self._unavailable = True
                _LOGGER.info("The Geoportal cannot be reached")
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
            )
        if self._unavailable:
            self._unavailable = False
            _LOGGER.info("The Geoportal can be reached again")
        return data

    def _update_removed_issue(self, subentry: ConfigSubentry, *, missing: bool) -> None:
        """Offer to delete a station that has not been listed for a while."""
        issue_id = removed_issue_id(subentry)
        if not missing:
            self._misses.pop(subentry.subentry_id, None)
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        misses = self._misses[subentry.subentry_id] = (
            self._misses.get(subentry.subentry_id, 0) + 1
        )
        if misses < MISSES_BEFORE_ISSUE:
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key="station_removed",
            translation_placeholders={"name": subentry.title},
            data={
                "entry_id": self.config_entry.entry_id,
                "subentry_id": subentry.subentry_id,
            },
        )
