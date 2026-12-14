"""Config flow for Spain fuel prices (Geoportal Gasolineras)."""

import logging
from typing import Any, override

from aioprecioscarburantes import (
    FuelType,
    PreciosCarburantes,
    PreciosCarburantesError,
    PreciosCarburantesNotFoundError,
    Station,
)
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentry,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.const import (
    CONF_ENTITY_ID,
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LONGITUDE,
    CONF_NAME,
    PERCENTAGE,
    UnitOfLength,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    LocationSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
from homeassistant.util.location import distance
import voluptuous as vol

from .const import (
    CONF_DISCOUNT_CENTS,
    CONF_DISCOUNT_PERCENT,
    CONF_FUELS,
    CONF_MAP_FUEL,
    CONF_MUNICIPALITY_ID,
    CONF_PROVINCE_ID,
    CONF_RADIUS,
    CONF_SHOW_ON_MAP,
    CONF_STATION_ID,
    DOMAIN,
    SUBENTRY_TYPE_STATION,
    SUBENTRY_TYPE_ZONE,
)
from .coordinator import zone_fuels
from .names import brand_name, clean_address, municipality_name, station_name

_LOGGER = logging.getLogger(__name__)

DEFAULT_RADIUS = 10

# "Home" in the languages of Spain, for the name of a zone around home
HOME_NAMES = {"es": "casa", "ca": "casa", "gl": "casa", "eu": "etxea"}


def _selector(options: list[SelectOptionDict], *, sort: bool = True) -> SelectSelector:
    """Return a dropdown, sorted by label unless told otherwise."""
    if sort:
        options = sorted(options, key=lambda option: option["label"])
    return SelectSelector(
        SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
    )


def _station_label(station: Station) -> str:
    return f"{brand_name(station.brand)} – {clean_address(station.address)}"


class GeoportalGasolinerasConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the single config entry; stations and zones are subentries."""

    VERSION = 1

    @classmethod
    @callback
    @override
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the subentry types: fuel stations and zones."""
        return {
            SUBENTRY_TYPE_STATION: StationSubentryFlow,
            SUBENTRY_TYPE_ZONE: ZoneSubentryFlow,
        }

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Check the service can be reached and create the entry."""
        errors: dict[str, str] = {}
        if user_input is not None:
            client = PreciosCarburantes(session=async_get_clientsession(self.hass))
            try:
                await client.get_provinces()
            except PreciosCarburantesError:
                _LOGGER.debug("Cannot reach the service", exc_info=True)
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="Spain fuel prices", data={})
        return self.async_show_form(step_id="user", errors=errors)


class _LocationSubentryFlow(ConfigSubentryFlow):
    """Shared province and municipality steps."""

    def __init__(self) -> None:
        """Initialize the flow."""
        self._province_id = ""
        self._municipality_id = ""
        self._municipality_name = ""

    @property
    def _client(self) -> PreciosCarburantes:
        return PreciosCarburantes(session=async_get_clientsession(self.hass))

    async def _async_after_municipality(self) -> SubentryFlowResult:
        """Continue once the municipality is chosen."""
        raise NotImplementedError  # pragma: no cover

    async def _async_province_options(self) -> list[SelectOptionDict] | None:
        """Return the provinces, or None if they cannot be fetched."""
        try:
            provinces = await self._client.get_provinces()
        except PreciosCarburantesError:
            _LOGGER.debug("Cannot get provinces", exc_info=True)
            return None
        return [
            SelectOptionDict(value=province.id, label=province.name.title())
            for province in provinces
        ]

    async def async_step_province(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose the province."""
        if user_input is not None:
            self._province_id = user_input[CONF_PROVINCE_ID]
            return await self.async_step_municipality()
        if (options := await self._async_province_options()) is None:
            return self.async_abort(reason="cannot_connect")
        return self.async_show_form(
            step_id="province",
            data_schema=vol.Schema(
                {vol.Required(CONF_PROVINCE_ID): _selector(options)}
            ),
        )

    async def async_step_municipality(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose the municipality."""
        try:
            municipalities = await self._client.get_municipalities(self._province_id)
        except PreciosCarburantesError:
            _LOGGER.debug("Cannot get municipalities", exc_info=True)
            return self.async_abort(reason="cannot_connect")
        names = {municipality.id: municipality.name for municipality in municipalities}
        if user_input is not None:
            self._municipality_id = user_input[CONF_MUNICIPALITY_ID]
            self._municipality_name = names.get(self._municipality_id, "")
            return await self._async_after_municipality()
        return self.async_show_form(
            step_id="municipality",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MUNICIPALITY_ID): _selector(
                        [
                            SelectOptionDict(value=key, label=name)
                            for key, name in names.items()
                        ]
                    )
                }
            ),
        )


class StationSubentryFlow(_LocationSubentryFlow):
    """Add a fuel station from a list, near home or by its code."""

    def __init__(self) -> None:
        """Initialize the flow."""
        super().__init__()
        self._stations: dict[str, Station] = {}
        self._labels: dict[str, str] = {}

    def _is_configured(self, station_id: str) -> bool:
        """Return if the station was already added."""
        return any(
            subentry.unique_id == station_id
            for subentry in self._get_entry().get_subentries_of_type(
                SUBENTRY_TYPE_STATION
            )
        )

    def _create(self, station: Station, data: dict[str, Any]) -> SubentryFlowResult:
        """Create the station subentry with a unique readable name."""
        if self._is_configured(station.id):
            return self.async_abort(reason="already_configured")
        taken = {subentry.title for subentry in self._get_entry().subentries.values()}
        return self.async_create_entry(
            title=station_name(station, taken),
            data={**data, CONF_STATION_ID: station.id, CONF_SHOW_ON_MAP: False},
            unique_id=station.id,
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose how to find the station."""
        return self.async_show_menu(
            step_id="user", menu_options=["province", "nearby", "station_code"]
        )

    async def async_step_station_code(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add a station by its code, also one with restricted sales."""
        errors: dict[str, str] = {}
        if user_input is not None:
            station_id = user_input[CONF_STATION_ID].strip()
            if self._is_configured(station_id):
                return self.async_abort(reason="already_configured")
            try:
                station = await self._client.get_station_by_id(station_id)
            except PreciosCarburantesNotFoundError:
                errors["base"] = "station_not_found"
            except PreciosCarburantesError:
                _LOGGER.debug("Cannot get station %s", station_id, exc_info=True)
                errors["base"] = "cannot_connect"
            else:
                return self._create(station, {})
        return self.async_show_form(
            step_id="station_code",
            data_schema=vol.Schema({vol.Required(CONF_STATION_ID): TextSelector()}),
            errors=errors,
        )

    async def async_step_nearby(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """List the stations of a province within a distance of home."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._province_id = user_input[CONF_PROVINCE_ID]
            radius = user_input[CONF_RADIUS] * 1000
            try:
                stations = await self._client.get_stations(self._province_id)
            except PreciosCarburantesError:
                _LOGGER.debug("Cannot get stations", exc_info=True)
                errors["base"] = "cannot_connect"
            else:
                home = (self.hass.config.latitude, self.hass.config.longitude)
                nearby: list[tuple[float, Station]] = []
                for station in stations:
                    if station.latitude is None or station.longitude is None:
                        continue
                    meters = distance(*home, station.latitude, station.longitude)
                    if (
                        meters is not None
                        and meters <= radius
                        and not self._is_configured(station.id)
                    ):
                        nearby.append((meters, station))
                nearby.sort(key=lambda item: item[0])
                self._stations = {station.id: station for _, station in nearby}
                self._labels = {
                    station.id: (
                        f"{_station_label(station)}, "
                        f"{municipality_name(station.municipality)} "
                        f"({meters / 1000:.1f} km)"
                    )
                    for meters, station in nearby
                }
                if self._stations:
                    return await self.async_step_station()
                errors["base"] = "no_stations_nearby"
        if (options := await self._async_province_options()) is None:
            return self.async_abort(reason="cannot_connect")
        return self.async_show_form(
            step_id="nearby",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PROVINCE_ID): _selector(options),
                    vol.Required(CONF_RADIUS, default=DEFAULT_RADIUS): NumberSelector(
                        NumberSelectorConfig(
                            min=1,
                            max=100,
                            mode=NumberSelectorMode.BOX,
                            unit_of_measurement=UnitOfLength.KILOMETERS,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    @override
    async def _async_after_municipality(self) -> SubentryFlowResult:
        """List the stations of the municipality."""
        try:
            stations = await self._client.get_stations(
                self._province_id, self._municipality_id
            )
        except PreciosCarburantesError:
            _LOGGER.debug("Cannot get stations", exc_info=True)
            return self.async_abort(reason="cannot_connect")
        self._stations = {
            station.id: station
            for station in stations
            if not self._is_configured(station.id)
        }
        if not self._stations:
            return self.async_abort(reason="no_stations")
        labels = [_station_label(station) for station in self._stations.values()]
        self._labels = dict(
            sorted(
                (
                    (
                        station.id,
                        f"{label} (#{station.id})"
                        if labels.count(label) > 1
                        else label,
                    )
                    for station, label in zip(
                        self._stations.values(), labels, strict=True
                    )
                ),
                key=lambda item: item[1],
            )
        )
        return await self.async_step_station()

    async def async_step_station(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose the station."""
        if user_input is not None:
            station = self._stations[user_input[CONF_STATION_ID]]
            return self._create(
                station,
                {
                    CONF_PROVINCE_ID: station.province_id,
                    CONF_MUNICIPALITY_ID: station.municipality_id,
                },
            )
        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION_ID): _selector(
                        [
                            SelectOptionDict(value=key, label=label)
                            for key, label in self._labels.items()
                        ],
                        sort=False,
                    )
                }
            ),
        )

    async def _async_sold_fuels(self, subentry: ConfigSubentry) -> list[str] | None:
        """Return the fuels the station sells, and those chosen, in list order.

        From the last update, or from the Geoportal while the entry reloads.
        None if they cannot be known.
        """
        station_id: str = subentry.data[CONF_STATION_ID]
        entry = self._get_entry()
        station = None
        if entry.state is ConfigEntryState.LOADED:
            station = entry.runtime_data.data.stations.get(station_id)
        if station is None:
            try:
                station = await self._client.get_station_by_id(station_id)
            except PreciosCarburantesError:
                _LOGGER.debug("Cannot get station %s", station_id, exc_info=True)
                return None
        names = set(subentry.data.get(CONF_FUELS, [])) | {
            fuel.name.lower() for fuel in station.prices
        }
        return [fuel.name.lower() for fuel in FuelType if fuel.name.lower() in names]

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Rename the station, show it on the map and set its discount."""
        subentry = self._get_reconfigure_subentry()
        if (sold := await self._async_sold_fuels(subentry)) is None:
            return self.async_abort(reason="cannot_connect")
        errors: dict[str, str] = {}
        if user_input is not None and sold and not user_input.get(CONF_FUELS):
            errors[CONF_FUELS] = "no_fuel"
        elif user_input is not None:
            data = {
                key: value
                for key, value in subentry.data.items()
                if key not in (CONF_DISCOUNT_CENTS, CONF_DISCOUNT_PERCENT, CONF_FUELS)
            }
            chosen = set(user_input.get(CONF_FUELS, []))
            # All of them also follows the fuels it starts selling
            if not chosen >= set(sold):
                data[CONF_FUELS] = [fuel for fuel in sold if fuel in chosen]
            data[CONF_SHOW_ON_MAP] = user_input[CONF_SHOW_ON_MAP]
            if (fuel := user_input.get(CONF_MAP_FUEL)) and fuel in chosen:
                data[CONF_MAP_FUEL] = fuel
            else:
                data.pop(CONF_MAP_FUEL, None)
            # An empty or zero discount is not stored
            for key in (CONF_DISCOUNT_CENTS, CONF_DISCOUNT_PERCENT):
                if user_input.get(key):
                    data[key] = user_input[key]
            return self.async_update_and_abort(
                self._get_entry(),
                subentry,
                title=user_input[CONF_NAME].strip() or subentry.title,
                data=data,
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=subentry.title): TextSelector(),
                    vol.Required(
                        CONF_SHOW_ON_MAP,
                        default=subentry.data.get(CONF_SHOW_ON_MAP, False),
                    ): BooleanSelector(),
                    vol.Optional(
                        CONF_MAP_FUEL,
                        description={
                            "suggested_value": subentry.data.get(CONF_MAP_FUEL)
                        },
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=sold,
                            translation_key="fuel",
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Required(
                        CONF_FUELS, default=subentry.data.get(CONF_FUELS, sold)
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=sold,
                            translation_key="fuel",
                            mode=SelectSelectorMode.LIST,
                            multiple=True,
                        )
                    ),
                    vol.Optional(
                        CONF_DISCOUNT_CENTS,
                        description={
                            "suggested_value": subentry.data.get(CONF_DISCOUNT_CENTS)
                        },
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=0,
                            max=100,
                            step=0.1,
                            mode=NumberSelectorMode.BOX,
                            unit_of_measurement="c€",
                        )
                    ),
                    vol.Optional(
                        CONF_DISCOUNT_PERCENT,
                        description={
                            "suggested_value": subentry.data.get(CONF_DISCOUNT_PERCENT)
                        },
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=0,
                            max=100,
                            step=0.1,
                            mode=NumberSelectorMode.BOX,
                            unit_of_measurement=PERCENTAGE,
                        )
                    ),
                }
            ),
            errors=errors,
        )


def _fuel_selector() -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=[fuel.name.lower() for fuel in FuelType],
            translation_key="fuel",
            mode=SelectSelectorMode.DROPDOWN,
            multiple=True,
        )
    )


def _fuels(user_input: dict[str, Any]) -> list[FuelType]:
    """Return the chosen fuels, in the order of the list, without repeats."""
    chosen = set(user_input[CONF_FUELS])
    return [fuel for fuel in FuelType if fuel.name.lower() in chosen]


def _zone_title(fuels: list[FuelType], *place: str) -> str:
    """Name a zone after its fuel, if only one, and its place."""
    parts = [fuels[0].value] if len(fuels) == 1 else []
    return " – ".join(part for part in (*parts, *place) if part)


class ZoneSubentryFlow(_LocationSubentryFlow):
    """Follow the lowest and average price of a fuel in a municipality or area."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose a municipality or a distance."""
        return self.async_show_menu(step_id="user", menu_options=["province", "area"])

    def _is_configured(self, unique_id: str) -> bool:
        return any(
            subentry.unique_id == unique_id
            for subentry in self._get_entry().subentries.values()
        )

    async def async_step_area(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose the fuel, the distance and a place or someone to follow."""
        errors: dict[str, str] = {}
        if user_input is not None and not user_input.get(CONF_FUELS):
            errors[CONF_FUELS] = "no_fuel"
        elif user_input is not None:
            fuels = _fuels(user_input)
            radius: float = user_input[CONF_RADIUS]
            data: dict[str, Any] = {
                CONF_FUELS: [fuel.name.lower() for fuel in fuels],
                CONF_RADIUS: radius,
            }
            if entity_id := user_input.get(CONF_ENTITY_ID):
                data[CONF_ENTITY_ID] = entity_id
                state = self.hass.states.get(entity_id)
                place = state.name if state else entity_id
                center = entity_id
            else:
                location = user_input[CONF_LOCATION]
                data[CONF_LATITUDE] = round(location[CONF_LATITUDE], 5)
                data[CONF_LONGITUDE] = round(location[CONF_LONGITUDE], 5)
                at_home = (
                    distance(
                        self.hass.config.latitude,
                        self.hass.config.longitude,
                        data[CONF_LATITUDE],
                        data[CONF_LONGITUDE],
                    )
                    or 0
                ) < 100
                # Not the location name, which is often the home address
                language = self.hass.config.language.split("-")[0]
                place = HOME_NAMES.get(language, "home") if at_home else ""
                center = f"{data[CONF_LATITUDE]:.3f},{data[CONF_LONGITUDE]:.3f}"
            unique_id = f"area_{center}_{radius:g}"
            if self._is_configured(unique_id):
                return self.async_abort(reason="already_configured")
            title = (user_input.get(CONF_NAME) or "").strip() or _zone_title(
                fuels, f"{radius:g} km", place
            )
            return self.async_create_entry(title=title, data=data, unique_id=unique_id)
        return self.async_show_form(
            step_id="area",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_FUELS): _fuel_selector(),
                    vol.Required(CONF_RADIUS, default=DEFAULT_RADIUS): NumberSelector(
                        NumberSelectorConfig(
                            min=1,
                            max=50,
                            mode=NumberSelectorMode.BOX,
                            unit_of_measurement=UnitOfLength.KILOMETERS,
                        )
                    ),
                    vol.Required(
                        CONF_LOCATION,
                        default={
                            CONF_LATITUDE: self.hass.config.latitude,
                            CONF_LONGITUDE: self.hass.config.longitude,
                        },
                    ): LocationSelector(),
                    vol.Optional(CONF_ENTITY_ID): EntitySelector(
                        EntitySelectorConfig(domain=["person", "device_tracker"])
                    ),
                    vol.Optional(CONF_NAME): TextSelector(),
                }
            ),
            errors=errors,
        )

    @override
    async def _async_after_municipality(self) -> SubentryFlowResult:
        return await self.async_step_fuel()

    async def async_step_fuel(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose the fuels."""
        errors: dict[str, str] = {}
        if user_input is not None and not user_input.get(CONF_FUELS):
            errors[CONF_FUELS] = "no_fuel"
        elif user_input is not None:
            fuels = _fuels(user_input)
            unique_id = self._municipality_id
            if self._is_configured(unique_id):
                return self.async_abort(reason="already_configured")
            return self.async_create_entry(
                title=_zone_title(fuels, municipality_name(self._municipality_name)),
                data={
                    CONF_PROVINCE_ID: self._province_id,
                    CONF_MUNICIPALITY_ID: self._municipality_id,
                    CONF_FUELS: [fuel.name.lower() for fuel in fuels],
                },
                unique_id=unique_id,
            )
        return self.async_show_form(
            step_id="fuel",
            data_schema=vol.Schema({vol.Required(CONF_FUELS): _fuel_selector()}),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Rename the zone, change its fuels and, by distance, the distance."""
        zone = self._get_reconfigure_subentry()
        errors: dict[str, str] = {}
        if user_input is not None and not user_input.get(CONF_FUELS):
            errors[CONF_FUELS] = "no_fuel"
        elif user_input is not None:
            data = {
                **zone.data,
                CONF_FUELS: [fuel.name.lower() for fuel in _fuels(user_input)],
            }
            if CONF_RADIUS in user_input:
                data[CONF_RADIUS] = user_input[CONF_RADIUS]
            return self.async_update_and_abort(
                self._get_entry(),
                zone,
                title=user_input[CONF_NAME].strip() or zone.title,
                data=data,
            )
        schema: dict[Any, Any] = {
            vol.Required(CONF_NAME, default=zone.title): TextSelector(),
            vol.Required(
                CONF_FUELS, default=[fuel.name.lower() for fuel in zone_fuels(zone)]
            ): _fuel_selector(),
        }
        if CONF_RADIUS in zone.data:
            schema[vol.Required(CONF_RADIUS, default=zone.data[CONF_RADIUS])] = (
                NumberSelector(
                    NumberSelectorConfig(
                        min=1,
                        max=50,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement=UnitOfLength.KILOMETERS,
                    )
                )
            )
        return self.async_show_form(
            step_id="reconfigure", data_schema=vol.Schema(schema), errors=errors
        )
