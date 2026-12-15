"""Data update coordinator for Spain fuel prices (Geoportal Gasolineras)."""

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import Any, override

from aioprecioscarburantes import (
    FuelType,
    PreciosCarburantes,
    PreciosCarburantesError,
    PreciosCarburantesNotFoundError,
    SaleType,
    Station,
)
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import (
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    CONF_ENTITY_ID,
    CONF_LATITUDE,
    CONF_LONGITUDE,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from homeassistant.util.location import distance

from .const import (
    CONF_DISCOUNT_CENTS,
    CONF_DISCOUNT_PERCENT,
    CONF_FUEL,
    CONF_FUELS,
    CONF_MAP_FUEL,
    CONF_MUNICIPALITY_ID,
    CONF_PROVINCE_ID,
    CONF_RADIUS,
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

# Prices rarely change within a few hours: when the Geoportal fails, the last
# ones are kept this long, and it is asked again after a few minutes
KEEP_PRICES_FOR = timedelta(hours=3)
RETRY_INTERVAL = timedelta(minutes=5)

# A zone that follows someone is updated when they move a quarter of its radius,
# at most this often
FOLLOW_MIN_INTERVAL = timedelta(minutes=5)

type GeoportalGasolinerasConfigEntry = ConfigEntry[GeoportalGasolinerasCoordinator]


@dataclass
class ZoneData:
    """Prices of a zone's fuel at the public stations of the zone."""

    # Price by station id
    prices: dict[str, float]
    # The cheapest station, if known
    cheapest: Station | None = None
    # Distance from the centre in km, by station id (zones by distance only)
    distances: dict[str, float] = field(default_factory=dict)


@dataclass
class GeoportalGasolinerasData:
    """Fetched stations."""

    # Configured stations by id
    stations: dict[str, Station] = field(default_factory=dict)
    # Zones by subentry id, and fuel
    zones: dict[str, dict[FuelType, ZoneData]] = field(default_factory=dict)


def subentries_of_type(entry: ConfigEntry, subentry_type: str) -> list[ConfigSubentry]:
    """Return the subentries of a type (ConfigEntry has a method since 2026)."""
    return [
        subentry
        for subentry in entry.subentries.values()
        if subentry.subentry_type == subentry_type
    ]


def is_followed(station: ConfigSubentry, fuel: FuelType) -> bool:
    """Return if a fuel of a station has sensors; all of them unless chosen."""
    chosen: list[str] | None = station.data.get(CONF_FUELS)
    return chosen is None or fuel.name.lower() in chosen


def map_fuel(station: ConfigSubentry, sold: Iterable[FuelType]) -> FuelType | None:
    """Return the fuel whose sensor has the location, so the map has one marker.

    The chosen one, or the first followed fuel the station sells.
    """
    followed = [
        fuel for fuel in FuelType if fuel in set(sold) and is_followed(station, fuel)
    ]
    chosen = station.data.get(CONF_MAP_FUEL)
    for fuel in followed:
        if fuel.name.lower() == chosen:
            return fuel
    return followed[0] if followed else None


def zone_fuels(zone: ConfigSubentry) -> list[FuelType]:
    """Return the fuels of a zone."""
    names: list[str] = zone.data.get(CONF_FUELS) or [zone.data[CONF_FUEL]]
    return [FuelType[name.upper()] for name in names]


def zone_center(
    hass: HomeAssistant, zone: ConfigSubentry
) -> tuple[float, float] | None:
    """Return the centre of a zone by distance: a place, or where someone is."""
    if entity_id := zone.data.get(CONF_ENTITY_ID):
        state = hass.states.get(entity_id)
        if state is None:
            return None
        latitude = state.attributes.get(ATTR_LATITUDE)
        longitude = state.attributes.get(ATTR_LONGITUDE)
        if latitude is None or longitude is None:
            return None
        return float(latitude), float(longitude)
    return zone.data[CONF_LATITUDE], zone.data[CONF_LONGITUDE]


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
        # When each station and zone was last fetched, and its data
        self._fetched: dict[tuple[str, ...], tuple[datetime, Any]] = {}
        # Stations found by distance, to name the cheapest without asking again
        self._cache: dict[str, Station] = {}
        # When a zone that follows someone was last updated because they moved
        self._last_follow = dt_util.utcnow()

    @override
    async def _async_update_data(self) -> GeoportalGasolinerasData:
        """Fetch every station and zone, all at once.

        A station or zone that cannot be fetched is left out, so only its
        entities become unavailable.
        """
        entry = self.config_entry
        stations = subentries_of_type(entry, SUBENTRY_TYPE_STATION)
        zones = subentries_of_type(entry, SUBENTRY_TYPE_ZONE)
        zone_fuels_list = [(zone, fuel) for zone in zones for fuel in zone_fuels(zone)]
        results = await asyncio.gather(
            *(
                self.client.get_station_by_id(subentry.data[CONF_STATION_ID])
                for subentry in stations
            ),
            *(self._async_fetch_zone(zone, fuel) for zone, fuel in zone_fuels_list),
            return_exceptions=True,
        )

        data = GeoportalGasolinerasData()
        now = dt_util.utcnow()
        failed = kept = 0
        for subentry, result in zip(stations, results[: len(stations)], strict=True):
            station_id: str = subentry.data[CONF_STATION_ID]
            if isinstance(result, PreciosCarburantesNotFoundError):
                self._update_removed_issue(subentry, missing=True)
            elif isinstance(result, PreciosCarburantesError):
                _LOGGER.debug("Cannot fetch %s: %s", subentry.title, result)
                failed += 1
                if (previous := self._kept(("station", station_id), now)) is not None:
                    data.stations[station_id] = previous
                    kept += 1
            elif isinstance(result, BaseException):
                raise result
            else:
                data.stations[station_id] = result
                self._fetched[("station", station_id)] = (now, result)
                self._update_removed_issue(subentry, missing=False)
        for (zone, fuel), result in zip(
            zone_fuels_list, results[len(stations) :], strict=True
        ):
            key = ("zone", zone.subentry_id, fuel)
            if isinstance(result, PreciosCarburantesError):
                _LOGGER.debug("Cannot fetch %s (%s): %s", zone.title, fuel, result)
                failed += 1
                if (previous := self._kept(key, now)) is not None:
                    data.zones.setdefault(zone.subentry_id, {})[fuel] = previous
                    kept += 1
            elif isinstance(result, BaseException):
                raise result
            elif result is not None:
                data.zones.setdefault(zone.subentry_id, {})[fuel] = result
                self._fetched[key] = (now, result)

        # After a failure, try again soon; prices are kept meanwhile
        self.update_interval = RETRY_INTERVAL if failed else SCAN_INTERVAL
        if failed and failed == len(results):
            if not self._unavailable:
                self._unavailable = True
                _LOGGER.info("The Geoportal cannot be reached")
            if not kept:
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key="cannot_connect",
                )
        elif self._unavailable:
            self._unavailable = False
            _LOGGER.info("The Geoportal can be reached again")
        return data

    def _kept(self, key: tuple[str, ...], now: datetime) -> Any:
        """Return the last data of a station or zone, while not too old."""
        if (fetched := self._fetched.get(key)) is None:
            return None
        when, value = fetched
        return value if now - when < KEEP_PRICES_FOR else None

    @callback
    def async_follow_zone_entities(self) -> None:
        """Update the zones that follow someone when they move far enough.

        At most once every few minutes, so a trip does not flood the Geoportal.
        """
        zones = [
            zone
            for zone in subentries_of_type(self.config_entry, SUBENTRY_TYPE_ZONE)
            if CONF_ENTITY_ID in zone.data
        ]
        if not zones:
            return
        last: dict[str, tuple[float, float] | None] = {
            zone.subentry_id: zone_center(self.hass, zone) for zone in zones
        }

        @callback
        def _moved(event: Event[EventStateChangedData]) -> None:
            if dt_util.utcnow() - self._last_follow < FOLLOW_MIN_INTERVAL:
                return
            for zone in zones:
                if zone.data[CONF_ENTITY_ID] != event.data["entity_id"]:
                    continue
                center = zone_center(self.hass, zone)
                before = last[zone.subentry_id]
                if center is None or (
                    before is not None
                    and (distance(*before, *center) or 0)
                    < zone.data[CONF_RADIUS] * 1000 / 4
                ):
                    continue
                last[zone.subentry_id] = center
                self._last_follow = dt_util.utcnow()
                self.config_entry.async_create_background_task(
                    self.hass, self.async_refresh(), "geoportal_gasolineras_follow"
                )
                return

        self.config_entry.async_on_unload(
            async_track_state_change_event(
                self.hass, {zone.data[CONF_ENTITY_ID] for zone in zones}, _moved
            )
        )

    async def _async_fetch_zone(
        self, zone: ConfigSubentry, fuel: FuelType
    ) -> ZoneData | None:
        """Fetch a fuel of a zone; None if its centre is not known."""
        if CONF_MUNICIPALITY_ID in zone.data:
            stations = await self.client.get_stations(
                zone.data[CONF_PROVINCE_ID], zone.data[CONF_MUNICIPALITY_ID], fuel
            )
            # Like the stations people can use: only public sales
            selling = [
                station
                for station in stations
                if station.sale_type is SaleType.PUBLIC and fuel in station.prices
            ]
            return ZoneData(
                prices={station.id: station.prices[fuel] for station in selling},
                cheapest=min(
                    selling, key=lambda station: station.prices[fuel], default=None
                ),
            )
        if (center := zone_center(self.hass, zone)) is None:
            return None
        nearby = await self.client.get_prices_nearby(
            *center, zone.data[CONF_RADIUS], fuel
        )
        zone_data = ZoneData(
            prices={price.station_id: price.price for price in nearby},
            distances={price.station_id: price.distance for price in nearby},
        )
        if nearby:
            # Its name and address, which the search by distance does not give
            cheapest_id = min(nearby, key=lambda price: price.price).station_id
            if (station := self._cache.get(cheapest_id)) is None:
                station = self._cache[
                    cheapest_id
                ] = await self.client.get_station_by_id(cheapest_id)
            zone_data.cheapest = station
        return zone_data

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
