# Spain fuel prices

[Castellano](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.md) · **English** · [Català](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.ca.md) · [Galego](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.gl.md) · [Euskara](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.eu.md)

[![Version](https://img.shields.io/github/v/release/jjprz/home-assistant-geoportal-gasolineras?label=version)](https://github.com/jjprz/home-assistant-geoportal-gasolineras/releases)
[![Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)
[![License](https://img.shields.io/github/license/jjprz/home-assistant-geoportal-gasolineras)](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/LICENSE)

Home Assistant integration with the prices of **every fuel station in Spain**, from [Geoportal Gasolineras](https://geoportalgasolineras.es), the website where every station must publish them. No account or API key needed.

![Fuel stations in Madrid, one with a discount, and a 5 km zone](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/cards-en.png)

## What you can do

- **Your stations**: the price of each fuel, and whether the station is open now, from its opening hours.
- **Zones**: the lowest price, the average and the cheapest station of a municipality or within a distance of a place.
- **On a trip**: a zone that follows your phone and tells you where to fill up cheapest wherever you are.
- **Discounts**: the price you actually pay with your fuel card.
- **Cooperatives**: also the stations that only sell to members or fleets.
- **Map**: your stations on the map card, with one marker per station.
- **Automations**: the `get_prices` action, and alerts when a price drops or a station closes.

Available in English, Spanish, Catalan, Galician and Basque.

![Map with fuel stations in Madrid](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/map-en.png)

## Installation

Requires Home Assistant 2025.9 or later. From 2026.11 it is installed from the Marketplace; in earlier versions, from HACS.

<!-- ha-marketplace:exclude-start -->
[![Open in your Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)

1. In Home Assistant, go to **Settings** > **Marketplace**.
2. Search for **Spain fuel prices** and install it. If it is not listed yet, add this repository by its link: `https://github.com/jjprz/home-assistant-geoportal-gasolineras`.
3. Restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

Then add it with this button, or from **Settings** > **Devices & services** > **Add integration**, searching for **Spain fuel prices**:

[![Add the integration to your Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=geoportal_gasolineras)

It creates a single entry; add your fuel stations and zones to it.

## Fuel stations

On the integration page, select **Add fuel station** and choose how to find it:

- **Choose from a list**: province, municipality and station.
- **Near home**: a province and a distance; stations are listed closest first.
- **Enter the station code**: find it on the [Geoportal Gasolineras](https://geoportalgasolineras.es) map and open its page; the code is the number in the page address.

Each station is a device, such as "Repsol Madrid", with:

- **A price sensor per fuel**, in €/L (€/kg for natural gas, biogas, hydrogen and ammonia).
- **Open**: from its published opening hours, it changes at the exact opening and closing time. Unknown if the opening hours cannot be understood.

In **Reconfigure**, in its menu, you can:

- Rename it.
- **Choose the fuels** that have sensors. All the fuels it sells by default, also the ones it starts selling.
- **Show it on the map**. A single sensor has the location, the first fuel's or the one chosen in **Fuel on the map**, so there is one marker.
- Set a **discount**, in cents per litre, as a percentage, or both (the percentage first). A **… with discount** sensor is added for each fuel, except AdBlue, with the price you pay. The normal sensors keep the price at the pump.

## Zones

A zone compares one or more fuels at the stations **selling to the public** in an area. Select **Add zone** and choose:

- **In a municipality**: province, municipality and fuels.
- **Within a distance**: fuels, distance and place (your home by default). In **Follow** you can choose a person or a device, such as your phone, and the zone moves with them. It is updated every 30 minutes, and also when they move a quarter of the distance, at most every 5 minutes.

For each fuel it has **Lowest price**, **Average price** and **Cheapest station**, whose attributes are its code, its price, the number of stations compared and, in zones by distance, its distance in km. When a zone has several fuels, each sensor has its fuel in its name, such as **Lowest price of Gasoleo A**.

In **Reconfigure** you can change the name, the fuels and the distance.

## Action `get_prices`

Returns the prices of your stations. With a fuel, only the stations selling it, cheapest first (counting their discount).

```yaml
action: geoportal_gasolineras.get_prices
data:
  fuel: diesel_a
response_variable: prices
```

Each item of `stations` has `name`, `station_id`, `address`, `municipality` and `open`, plus `price` with a fuel or `prices` with every fuel. With a discount, also `discounted_price` or `discounted_prices`.

## Examples

Notify when diesel drops below 1.50 €/L:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.repsol_madrid_diesel_a
    below: 1.5
actions:
  - action: notify.mobile_app_phone
    data:
      message: "Diesel A at {{ states('sensor.repsol_madrid_diesel_a') }} €/L"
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

To see whether a price goes up or down, use the **Statistics** helper (for example, the change over 7 days) or the **Trend** helper, in **Settings** > **Devices & services** > **Helpers**.

## Data updates

Every 30 minutes, with one request per station and one per zone and fuel, all at the same time. Many stations change their prices several times a day, mostly at midnight and in the morning. If the Geoportal fails, the last prices are kept for up to 3 hours and it is asked again every 5 minutes.

## Known limitations

- The data comes from the service behind the Geoportal website, which is not documented and may change without notice.
- Some stations publish opening hours that cannot be understood, such as "L: 24H"; their **Open** sensor is unknown.
- Zones only count stations selling to the public.

## Troubleshooting

- **Cannot connect**: the Geoportal website is sometimes slow or down. The last prices are kept for up to 3 hours and it is asked again every 5 minutes.
- **A station is no longer listed**: if it closes or stops publishing prices, after a few updates a repair issue appears in **Settings** > **System** > **Repairs** to remove it.
- **A price sensor is unavailable**: the station stopped selling that fuel.

Anything else? Open an [issue](https://github.com/jjprz/home-assistant-geoportal-gasolineras/issues).

## Removal

Remove the integration from **Settings** > **Devices & services**. To remove one station or zone, select **Delete** in its menu.

## Credits

Data: Geoportal Gasolineras. The logo is the Geoportal Gasolineras logo. This integration is not affiliated with Geoportal Gasolineras. Library: [aioprecioscarburantes](https://github.com/jjprz/aioprecioscarburantes).
