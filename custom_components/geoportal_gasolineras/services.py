"""Actions for Spain fuel prices (Geoportal Gasolineras)."""

from typing import Any, cast

from aioprecioscarburantes import FuelType, parse_schedule
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .const import CONF_FUEL, CONF_STATION_ID, DOMAIN, SUBENTRY_TYPE_STATION
from .coordinator import (
    GeoportalGasolinerasConfigEntry,
    discounted_price,
    has_discount,
    is_followed,
    subentries_of_type,
)
from .names import clean_address, municipality_name

SERVICE_GET_PRICES = "get_prices"

GET_PRICES_SCHEMA = vol.Schema(
    {vol.Optional(CONF_FUEL): vol.In([fuel.name.lower() for fuel in FuelType])}
)


async def _async_get_prices(call: ServiceCall) -> ServiceResponse:
    """Return the prices of the configured stations."""
    entries: list[GeoportalGasolinerasConfigEntry] = (
        call.hass.config_entries.async_loaded_entries(DOMAIN)
    )
    if not entries:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )
    entry = entries[0]
    data = entry.runtime_data.data
    fuel = FuelType[call.data[CONF_FUEL].upper()] if CONF_FUEL in call.data else None
    now = dt_util.now()

    stations: list[dict[str, Any]] = []
    for subentry in subentries_of_type(entry, SUBENTRY_TYPE_STATION):
        station = data.stations.get(subentry.data[CONF_STATION_ID])
        if station is None:
            continue
        prices = {
            key: price
            for key, price in station.prices.items()
            if is_followed(subentry, key)
        }
        if fuel is not None and fuel not in prices:
            continue
        schedule = parse_schedule(station.schedule)
        item: dict[str, Any] = {
            "name": subentry.title,
            "station_id": station.id,
            "address": clean_address(station.address),
            "municipality": municipality_name(station.municipality),
            "open": None if schedule is None else schedule.is_open(now),
        }
        if fuel is None:
            item["prices"] = {key.name.lower(): price for key, price in prices.items()}
        else:
            item["price"] = prices[fuel]
        if has_discount(subentry):
            if fuel is None:
                item["discounted_prices"] = {
                    key: discounted_price(subentry, price)
                    for key, price in item["prices"].items()
                    if key != FuelType.ADBLUE.name.lower()
                }
            elif fuel is not FuelType.ADBLUE:
                item["discounted_price"] = discounted_price(subentry, item["price"])
        stations.append(item)
    if fuel is not None:
        # Cheapest first, by what is actually paid
        stations.sort(key=lambda item: item.get("discounted_price", item["price"]))
    return cast(ServiceResponse, {"stations": stations})


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_PRICES,
        _async_get_prices,
        schema=GET_PRICES_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
