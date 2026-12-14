"""The Spain fuel prices (Geoportal Gasolineras) integration."""

from aioprecioscarburantes import FuelType
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    config_validation as cv,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.typing import ConfigType

from .const import CONF_STATION_ID, DOMAIN, SUBENTRY_TYPE_STATION
from .coordinator import (
    GeoportalGasolinerasConfigEntry,
    GeoportalGasolinerasCoordinator,
    has_discount,
    is_followed,
    removed_issue_id,
    subentries_of_type,
)
from .services import async_setup_services

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions."""
    async_setup_services(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: GeoportalGasolinerasConfigEntry
) -> bool:
    """Set up the fuel stations and zones of the config entry."""
    _async_remove_stale_issues(hass, entry)
    _async_remove_updated_at_sensors(hass, entry)
    _async_remove_discount_sensors(hass, entry)
    coordinator = GeoportalGasolinerasCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    coordinator.async_follow_zone_entities()
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _async_remove_stale_issues(
    hass: HomeAssistant, entry: GeoportalGasolinerasConfigEntry
) -> None:
    """Delete the issues of stations that were removed."""
    current = {removed_issue_id(subentry) for subentry in entry.subentries.values()}
    for domain, issue_id in list(ir.async_get(hass).issues):
        if (
            domain == DOMAIN
            and issue_id.startswith("station_removed_")
            and issue_id not in current
        ):
            ir.async_delete_issue(hass, DOMAIN, issue_id)


def _async_remove_updated_at_sensors(
    hass: HomeAssistant, entry: GeoportalGasolinerasConfigEntry
) -> None:
    """Delete the "Prices updated" sensors of version 1.1 and earlier."""
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.domain == "sensor" and entity.unique_id.endswith("_updated_at"):
            registry.async_remove(entity.entity_id)


def _async_remove_discount_sensors(
    hass: HomeAssistant, entry: GeoportalGasolinerasConfigEntry
) -> None:
    """Delete the sensors of fuels not followed, and unused discounted prices."""
    stations = {
        subentry.subentry_id: subentry
        for subentry in subentries_of_type(entry, SUBENTRY_TYPE_STATION)
    }
    without = {
        subentry_id
        for subentry_id, subentry in stations.items()
        if not has_discount(subentry)
    }
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        station = stations.get(entity.config_subentry_id or "")
        if station is not None and entity.domain == "sensor":
            key = entity.unique_id.removeprefix(f"{station.data[CONF_STATION_ID]}_")
            fuel = FuelType.__members__.get(key.removesuffix("_discounted").upper())
            if fuel is not None and not is_followed(station, fuel):
                registry.async_remove(entity.entity_id)
                continue
        # Discounts are for fuels, not for AdBlue
        if entity.unique_id.endswith("_adblue_discounted") or (
            entity.unique_id.endswith("_discounted")
            and entity.config_subentry_id in without
        ):
            registry.async_remove(entity.entity_id)


async def _async_update_listener(
    hass: HomeAssistant, entry: GeoportalGasolinerasConfigEntry
) -> None:
    """Reload when a station or zone is added, changed or removed."""
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: GeoportalGasolinerasConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
