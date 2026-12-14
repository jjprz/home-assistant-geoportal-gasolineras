"""Sensors for Spain fuel prices (Geoportal Gasolineras)."""

from statistics import mean
from typing import Any, override

from aioprecioscarburantes import FuelType
from homeassistant.components.sensor import (
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import (
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    CURRENCY_EURO,
    UnitOfMass,
    UnitOfVolume,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTRIBUTION,
    CONF_FUEL,
    CONF_SHOW_ON_MAP,
    CONF_STATION_ID,
    CONFIGURATION_URL,
    DOMAIN,
    SUBENTRY_TYPE_STATION,
    SUBENTRY_TYPE_ZONE,
)
from .coordinator import (
    GeoportalGasolinerasConfigEntry,
    GeoportalGasolinerasCoordinator,
    ZoneData,
    discounted_price,
    has_discount,
    is_followed,
    map_fuel,
    subentries_of_type,
    zone_fuels,
)
from .entity import StationEntity
from .names import brand_name, clean_address

# Coordinator is used to centralize the data updates
PARALLEL_UPDATES = 0

# Fuels sold by weight; the rest are sold by volume
FUELS_PER_KG = {
    FuelType.AMMONIA,
    FuelType.COMPRESSED_BIOGAS,
    FuelType.LIQUEFIED_BIOGAS,
    FuelType.COMPRESSED_NATURAL_GAS,
    FuelType.LIQUEFIED_NATURAL_GAS,
    FuelType.HYDROGEN,
}


def price_unit(fuel: FuelType) -> str:
    """Return EUR per litre or per kilogram."""
    unit = UnitOfMass.KILOGRAMS if fuel in FUELS_PER_KG else UnitOfVolume.LITERS
    return f"{CURRENCY_EURO}/{unit}"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GeoportalGasolinerasConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the station and zone sensors."""
    coordinator = entry.runtime_data
    added: set[tuple[str, str]] = set()

    for zone in subentries_of_type(entry, SUBENTRY_TYPE_ZONE):
        fuels = zone_fuels(zone)
        async_add_entities(
            (
                ZoneSensor(coordinator, zone, fuel, key, len(fuels) > 1)
                for fuel in fuels
                for key in ("lowest_price", "average_price", "cheapest_station")
            ),
            config_subentry_id=zone.subentry_id,
        )

    @callback
    def async_add_station_sensors() -> None:
        """Add sensors for stations and fuels not seen before."""
        for subentry in subentries_of_type(entry, SUBENTRY_TYPE_STATION):
            station_id: str = subentry.data[CONF_STATION_ID]
            if (station := coordinator.data.stations.get(station_id)) is None:
                continue
            entities: list[SensorEntity] = []
            discounted = has_discount(subentry)
            for fuel in station.prices:
                if not is_followed(subentry, fuel):
                    continue
                if (station_id, fuel) not in added:
                    added.add((station_id, fuel))
                    entities.append(FuelPriceSensor(coordinator, subentry, fuel))
                    if discounted and fuel is not FuelType.ADBLUE:
                        entities.append(
                            DiscountedPriceSensor(coordinator, subentry, fuel)
                        )
            if entities:
                async_add_entities(entities, config_subentry_id=subentry.subentry_id)

    async_add_station_sensors()
    entry.async_on_unload(coordinator.async_add_listener(async_add_station_sensors))


class FuelPriceSensor(StationEntity, SensorEntity):
    """Price of one fuel at a station."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 3
    _unrecorded_attributes = frozenset({ATTR_LATITUDE, ATTR_LONGITUDE})

    def __init__(
        self,
        coordinator: GeoportalGasolinerasCoordinator,
        subentry: ConfigSubentry,
        fuel: FuelType,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, subentry, fuel.name.lower())
        self._fuel = fuel
        self._show_on_map: bool = subentry.data.get(CONF_SHOW_ON_MAP, False)
        self._subentry_for_map = subentry
        self._attr_translation_key = fuel.name.lower()
        self._attr_native_unit_of_measurement = price_unit(fuel)

    @property
    @override
    def available(self) -> bool:
        """Return if the station still sells this fuel."""
        station = self.station
        return (
            super().available and station is not None and self._fuel in station.prices
        )

    @property
    @override
    def native_value(self) -> float:
        """Return the price; only called while available."""
        assert self.station is not None
        return self.station.prices[self._fuel]

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the location for the map, if enabled."""
        station = self.station
        if (
            not self._show_on_map
            or station is None
            or station.latitude is None
            # A single marker per station
            or map_fuel(self._subentry_for_map, station.prices) is not self._fuel
        ):
            return None
        return {ATTR_LATITUDE: station.latitude, ATTR_LONGITUDE: station.longitude}


class DiscountedPriceSensor(FuelPriceSensor):
    """Price of one fuel at a station, minus the discount set for it."""

    def __init__(
        self,
        coordinator: GeoportalGasolinerasCoordinator,
        subentry: ConfigSubentry,
        fuel: FuelType,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, subentry, fuel)
        self._subentry = subentry
        key = f"{fuel.name.lower()}_discounted"
        self._attr_unique_id = f"{self._station_id}_{key}"
        self._attr_translation_key = key

    @property
    @override
    def native_value(self) -> float:
        """Return the discounted price; only called while available."""
        return discounted_price(self._subentry, super().native_value)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return no location: the map shows the real price."""
        return None


class ZoneSensor(CoordinatorEntity[GeoportalGasolinerasCoordinator], SensorEntity):
    """Lowest price, average price or cheapest station of a fuel in a zone."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GeoportalGasolinerasCoordinator,
        subentry: ConfigSubentry,
        fuel: FuelType,
        key: str,
        several: bool,
    ) -> None:
        """Initialize the sensor; with several fuels, its name has the fuel."""
        super().__init__(coordinator)
        self._key = key
        self._zone_id = subentry.subentry_id
        self._fuel = fuel
        if several:
            self._attr_translation_key = f"{key}_of_fuel"
            self._attr_translation_placeholders = {"fuel": fuel.value}
        else:
            self._attr_translation_key = key
        # Zones made with a single fuel keep the ids of their entities
        if subentry.data.get(CONF_FUEL) == fuel.name.lower():
            self._attr_unique_id = f"zone_{subentry.unique_id}_{key}"
        else:
            self._attr_unique_id = (
                f"zone_{subentry.unique_id}_{fuel.name.lower()}_{key}"
            )
        if key != "cheapest_station":
            self._attr_native_unit_of_measurement = price_unit(self._fuel)
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_suggested_display_precision = 3
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"zone_{subentry.unique_id}")},
            name=subentry.title,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=CONFIGURATION_URL,
        )

    @property
    def _zone(self) -> ZoneData | None:
        return self.coordinator.data.zones.get(self._zone_id, {}).get(self._fuel)

    @property
    @override
    def available(self) -> bool:
        """Return if some station sells the fuel."""
        zone = self._zone
        if not super().available or zone is None or not zone.prices:
            return False
        return self._key != "cheapest_station" or zone.cheapest is not None

    @property
    @override
    def native_value(self) -> float | str:
        """Return the value; only called while available."""
        zone = self._zone
        assert zone is not None
        prices = zone.prices.values()
        if self._key == "lowest_price":
            return min(prices)
        if self._key == "average_price":
            return round(mean(prices), 3)
        assert zone.cheapest is not None
        cheapest = zone.cheapest
        return f"{brand_name(cheapest.brand)} – {clean_address(cheapest.address)}"

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the id, price and distance of the cheapest station."""
        zone = self._zone
        if self._key != "cheapest_station" or zone is None or zone.cheapest is None:
            return None
        station_id = zone.cheapest.id
        attributes: dict[str, Any] = {
            CONF_STATION_ID: station_id,
            "price": zone.prices[station_id],
            "stations": len(zone.prices),
        }
        if station_id in zone.distances:
            attributes["distance"] = zone.distances[station_id]
        return attributes
