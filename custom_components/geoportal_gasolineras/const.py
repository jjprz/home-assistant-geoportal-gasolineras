"""Constants for the Spain fuel prices (Geoportal Gasolineras) integration."""

from datetime import timedelta

DOMAIN = "geoportal_gasolineras"

SUBENTRY_TYPE_STATION = "station"
SUBENTRY_TYPE_ZONE = "zone"

CONF_PROVINCE_ID = "province_id"
CONF_MUNICIPALITY_ID = "municipality_id"
CONF_STATION_ID = "station_id"
CONF_FUEL = "fuel"
# The fuels of a zone; zones made before version 1.5 have a single CONF_FUEL
CONF_FUELS = "fuels"
CONF_RADIUS = "radius"
CONF_SHOW_ON_MAP = "show_on_map"
# The fuel whose sensor is shown on the map; by default the first one
CONF_MAP_FUEL = "map_fuel"
# Discount per litre (or kg) in euro cents, and as a percentage of the price
CONF_DISCOUNT_CENTS = "discount_cents"
CONF_DISCOUNT_PERCENT = "discount_percent"

# How often the prices are read
SCAN_INTERVAL = timedelta(minutes=30)

ATTRIBUTION = "Data provided by Geoportal Gasolineras"
CONFIGURATION_URL = "https://geoportalgasolineras.es/"
