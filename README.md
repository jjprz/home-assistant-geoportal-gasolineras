# Spain fuel prices (Geoportal Gasolineras)

[Leer en español](README.es.md)

Home Assistant integration for the prices of fuel stations in Spain. It reads the prices from the [Geoportal Gasolineras](https://geoportalgasolineras.es) website, where every fuel station in Spain must publish them. No account or API key is needed.

![Two fuel stations, one with a discount, and a zone within 15 km of home](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/screenshot-en.png)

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

Then add it with this button, or go to **Settings** > **Devices & services** > **Add integration** and search for **Spain fuel prices**:

[![Add the integration to your Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=geoportal_gasolineras)

It creates a single entry; add your fuel stations and zones to it.

## Add a fuel station

On the **Spain fuel prices** integration page, select **Add fuel station** and choose how to find it:

- **Choose from a list**: province, municipality and fuel station. Stations that only sell to members or fleets, such as agricultural cooperatives, are listed too.
- **Near home**: a province and a distance; stations within that distance of your home location are listed, closest first.
- **Enter the station code**: search the station on the [Geoportal Gasolineras](https://geoportalgasolineras.es) map and open its page; the code is the number in the page address.

Each station is a device named after its brand and municipality, such as "Repsol La Roda de Andalucía". To rename it, show it on the map or choose which fuels have sensors, select **Reconfigure** in its menu. On the map each station has a single marker: the sensor of its first fuel, or of the one chosen in **Fuel on the map**. By default every fuel it sells has a sensor, also the ones it starts selling later.

### Discounts

If you get a discount at a station, such as with a fuel card, set it in **Reconfigure**: in euro cents per litre, as a percentage, or both (the percentage is applied first). A **… with discount** sensor is then added for each fuel (not for AdBlue), with the price you pay. The normal sensors keep the price at the pump, and zones compare those. Remove the discount to delete these sensors. The `get_prices` action also returns the discounted prices, and sorts by them.

## Add a zone

A zone compares the prices of one or more fuels at the fuel stations selling to the public in an area. Select **Add zone** and choose:

- **In a municipality**: the province, the municipality and the fuels.
- **Within a distance**: the fuels, a distance and a place (your home by default). To follow someone or a device instead, such as your phone on a trip, choose it in **Follow**: the zone moves with them. It is updated every 30 minutes, and also when they move a quarter of the distance, at most every 5 minutes.

## Entities

Each fuel station has:

- **Price sensors**: one for each fuel it sells, in €/L (€/kg for natural gas, biogas, hydrogen and ammonia). New fuels are added automatically.
- **Open**: on while the station is open, from its published opening hours. It changes at the opening and closing time. Unknown if the opening hours cannot be understood.

To change its name, its fuels or its distance, select **Reconfigure** in its menu.

Each zone has, for each fuel, **Lowest price**, **Average price** and **Cheapest station** (named after the fuel when the zone has several, such as **Lowest price of Gasoleo A**) (with the station code, the price, the number of stations compared and, in zones by distance, the distance in km as attributes).

## Action `geoportal_gasolineras.get_prices`

Returns the prices of your fuel stations. If a fuel is given, only the stations selling it are returned, cheapest first.

```yaml
action: geoportal_gasolineras.get_prices
data:
  fuel: diesel_a
response_variable: prices
```

Each item of `stations` has `name`, `station_id`, `address`, `municipality` and `open`, plus `price` when a fuel is given, or `prices` with every fuel otherwise. Stations with a discount also have `discounted_price` or `discounted_prices`.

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

Follow the trend of a price with the built-in helpers: **Statistics** (for example, the change over the last 7 days) or **Trend** (on while the price keeps rising or falling). Create them in **Settings** > **Devices & services** > **Helpers**.

## Data updates

The integration polls every 30 minutes, with one request per station and one per zone, all at the same time.

## Known limitations

- The data comes from the service behind the Geoportal Gasolineras website, which is not documented and may change without notice.
- Some stations publish opening hours that cannot be understood, such as "L: 24H"; their **Open** sensor is unknown.
- Zones only include stations with public sales.

## Troubleshooting

- **Cannot connect**: the Geoportal Gasolineras website is sometimes slow or down. The integration tries again on the next update.
- **A fuel station is no longer listed**: if it closes or stops reporting, a repair issue appears in **Settings** > **System** > **Repairs** after a few failed updates; select it to remove the station.
- **A price sensor is unavailable**: the station stopped selling that fuel.

## Removal

Remove the integration from **Settings** > **Devices & services**. To remove one station or zone, select **Delete** in its menu.

## Credits

Data: Geoportal Gasolineras. The logo is the Geoportal Gasolineras logo. This integration is not affiliated with Geoportal Gasolineras. Library: [aioprecioscarburantes](https://github.com/jjprz/aioprecioscarburantes).
