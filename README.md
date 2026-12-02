# Spain fuel prices (Geoportal Gasolineras)

[Leer en español](README.es.md)

Home Assistant integration for the prices of fuel stations in Spain. It uses the official data of the Spanish Ministry, the same shown on the [Geoportal Gasolineras](https://geoportalgasolineras.es) website. Every fuel station in Spain must report its prices to the Ministry. No account or API key is needed.

Use it to:

- Know the price of your usual fuel stations and whether they are open.
- Find the cheapest fuel station in your town.
- Get notified when the price of your fuel drops.

## Installation

Requires Home Assistant 2026.11 or later.

<!-- ha-marketplace:exclude-start -->
[![Open in your Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)

1. In Home Assistant, go to **Settings** > **Marketplace**.
2. Search for **Spain fuel prices** and install it. If it is not listed yet, add this repository by its link: `https://github.com/jjprz/home-assistant-geoportal-gasolineras`.
3. Restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

Then go to **Settings** > **Devices & services** > **Add integration** and search for **Spain fuel prices**. This creates a single entry; add your fuel stations and zones to it.

## Add a fuel station

On the **Spain fuel prices** integration page, select **Add fuel station** and choose how to find it:

- **Choose from a list**: province, municipality and fuel station.
- **Near home**: a province and a distance; stations within that distance of your home location are listed, closest first.
- **Enter the station code**: stations that only sell to members or fleets, such as agricultural cooperatives, can only be added this way. The code is the number at the end of the address of the station page on the Geoportal Gasolineras website.

Each station is a device named after its brand and municipality, such as "Repsol La Roda de Andalucía". To rename it or show it on the map, select **Reconfigure** in its menu.

## Add a zone

A zone compares the price of one fuel at all the fuel stations of a municipality. Select **Add zone**, then the province, the municipality and the fuel.

## Entities

Each fuel station has:

- **Price sensors**: one for each fuel it sells, in €/L (€/kg for natural gas, biogas, hydrogen and ammonia). New fuels are added automatically.
- **Open**: on while the station is open, from its published opening hours. It changes at the opening and closing time. Unknown if the opening hours cannot be understood.
- **Prices updated** (diagnostic): when the Ministry published the prices. Not for stations added by code.

Each zone has **Lowest price**, **Average price** and **Cheapest station** (with the station code, the price and the number of stations compared as attributes).

## Action `geoportal_gasolineras.get_prices`

Returns the prices of your fuel stations. If a fuel is given, only the stations selling it are returned, cheapest first.

```yaml
action: geoportal_gasolineras.get_prices
data:
  fuel: diesel_a
response_variable: prices
```

Each item of `stations` has `name`, `station_id`, `address`, `municipality` and `open`, plus `price` when a fuel is given, or `prices` with every fuel otherwise.

## Examples

Notify when diesel is cheap:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.repsol_la_roda_de_andalucia_diesel_a
    below: 1.5
actions:
  - action: notify.mobile_app_phone
    data:
      message: "Diesel A is at {{ states('sensor.repsol_la_roda_de_andalucia_diesel_a') }} €/L"
```

Tell the cheapest open station:

```yaml
sequence:
  - action: geoportal_gasolineras.get_prices
    data:
      fuel: diesel_a
    response_variable: prices
  - action: notify.mobile_app_phone
    data:
      message: >
        {% set cheapest = prices.stations | selectattr('open') | first %}
        {{ cheapest.name }}: {{ cheapest.price }} €/L
```

## Data updates

The integration polls every 30 minutes, which is how often the Ministry publishes new prices, with one request per municipality, however many stations and zones you have in it. Stations added by code are read one by one from the Geoportal Gasolineras website. If the Ministry's service is down, the stations of the affected municipalities are also read one by one from the Geoportal Gasolineras website until it is back; zones and **Prices updated** are unavailable meanwhile.

## Known limitations

- Stations that only sell to members or fleets are not in the Ministry's open data. When added by code, their data comes from the service behind the Geoportal Gasolineras website, which is not documented and may change.
- Some stations publish opening hours that cannot be understood, such as "L: 24H"; their **Open** sensor is unknown.
- Zones only include stations with public sales.
- At times the Ministry's server only accepts an old cipher (AES256-GCM-SHA384). The integration then retries with it, for that server only.

## Troubleshooting

- **Cannot connect**: the Ministry's service is sometimes slow or down. The integration tries again on the next update.
- **A fuel station is no longer listed**: if it closes or stops reporting, a repair issue appears in **Settings** > **System** > **Repairs** after a few failed updates; select it to remove the station.
- **A price sensor is unavailable**: the station stopped selling that fuel.

## Removal

Remove the integration from **Settings** > **Devices & services**. To remove one station or zone, select **Delete** in its menu.

## Credits

Data: Spanish Ministry for the Ecological Transition (Geoportal Gasolineras). The logo is the Geoportal Gasolineras logo. This integration is not affiliated with the Ministry. Library: [aioprecioscarburantes](https://github.com/jjprz/aioprecioscarburantes).
