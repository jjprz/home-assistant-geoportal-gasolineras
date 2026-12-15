# Precios de carburantes de España

**Castellano** · [English](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.en.md) · [Català](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.ca.md) · [Galego](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.gl.md) · [Euskara](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.eu.md)

[![Versión](https://img.shields.io/github/v/release/jjprz/home-assistant-geoportal-gasolineras?label=versi%C3%B3n)](https://github.com/jjprz/home-assistant-geoportal-gasolineras/releases)
[![Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)
[![Licencia](https://img.shields.io/github/license/jjprz/home-assistant-geoportal-gasolineras?label=licencia)](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/LICENSE)

Integración de Home Assistant con los precios de **todas las gasolineras de España**, sacados del [Geoportal Gasolineras](https://geoportalgasolineras.es), la web donde cada gasolinera está obligada a publicarlos. Sin cuentas ni claves.

![Gasolineras de Madrid, una con descuento, y una zona de 5 km](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/cards-es.png)

## Qué puedes hacer

- **Tus gasolineras**: el precio de cada combustible y si está abierta ahora, según su horario.
- **Zonas**: el precio mínimo, el medio y la gasolinera más barata de un municipio o a cierta distancia de un sitio.
- **De viaje**: una zona que sigue a tu móvil y te dice dónde repostar más barato allí donde estés.
- **Descuentos**: el precio que pagas de verdad con tu tarjeta de fidelización.
- **Cooperativas**: también las gasolineras que solo venden a socios o flotas.
- **Mapa**: tus gasolineras en la tarjeta de mapa, con un marcador por gasolinera.
- **Automatizaciones**: la acción `get_prices` y avisos cuando baja el precio o cierra una gasolinera.

Está en castellano, catalán, gallego, euskera e inglés.

![Mapa con gasolineras de Madrid](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/map-es.png)

## Instalación

Necesita Home Assistant 2025.9 o posterior. Desde la 2026.11 se instala desde el Marketplace; en versiones anteriores, desde HACS.

<!-- ha-marketplace:exclude-start -->
[![Abrir en el Marketplace de tu Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)

1. En Home Assistant, ve a **Ajustes** > **Marketplace**.
2. Busca **Spain fuel prices** e instálala. Si todavía no aparece, añade este repositorio por su enlace: `https://github.com/jjprz/home-assistant-geoportal-gasolineras`.
3. Reinicia Home Assistant.
<!-- ha-marketplace:exclude-end -->

Después añádela con este botón, o desde **Ajustes** > **Dispositivos y servicios** > **Añadir integración**, buscando **Spain fuel prices**:

[![Añadir la integración a tu Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=geoportal_gasolineras)

Se crea una sola entrada, y dentro añades tus gasolineras y zonas.

## Gasolineras

En la página de la integración, pulsa **Añadir gasolinera** y elige cómo encontrarla:

- **Elegir de una lista**: provincia, municipio y gasolinera.
- **Cerca de casa**: una provincia y una distancia; salen de la más cercana a la más lejana.
- **Escribir el código**: búscala en el mapa del [Geoportal Gasolineras](https://geoportalgasolineras.es) y abre su ficha; el código es el número de la dirección de la página.

Cada gasolinera es un dispositivo, por ejemplo «Repsol Madrid», con:

- **Un sensor de precio por combustible**, en €/L (€/kg para gas natural, biogás, hidrógeno y amoniaco).
- **Abierta**: según su horario publicado, cambia a la hora exacta de abrir y cerrar. Queda desconocido si el horario no se entiende.

En **Reconfigurar**, en su menú, puedes:

- Cambiarle el nombre.
- **Elegir los combustibles** que tienen sensor. Por defecto, todos los que vende, también los que empiece a vender.
- **Mostrarla en el mapa**. Lleva la ubicación un solo sensor, el del primer combustible o el que elijas en **Combustible en el mapa**, para que salga un único marcador.
- Poner un **descuento**, en céntimos por litro, en porcentaje o los dos (primero el porcentaje). Se añade un sensor **… con descuento** por cada combustible, salvo el AdBlue, con el precio que pagas. Los sensores normales siguen con el precio del surtidor.

## Zonas

Una zona compara uno o varios combustibles en las gasolineras **de venta al público** de un área. Pulsa **Añadir zona** y elige:

- **En un municipio**: provincia, municipio y combustibles.
- **Por distancia**: combustibles, distancia y sitio (por defecto, tu casa). En **Seguir a** puedes elegir una persona o un dispositivo, como tu móvil, y la zona se mueve con él. Se actualiza cada 30 minutos y también cuando se mueve una cuarta parte de la distancia, como mucho cada 5 minutos.

Por cada combustible tiene **Precio mínimo**, **Precio medio** y **Gasolinera más barata**, que lleva como atributos su código, su precio, cuántas gasolineras se comparan y, en las zonas por distancia, a cuántos km está. Si la zona tiene varios combustibles, cada sensor lleva el suyo en el nombre, por ejemplo **Precio mínimo de Gasoleo A**.

En **Reconfigurar** puedes cambiar el nombre, los combustibles y la distancia.

## Acción `get_prices`

Devuelve los precios de tus gasolineras. Si eliges un combustible, solo las que lo venden, de la más barata a la más cara (contando su descuento).

```yaml
action: geoportal_gasolineras.get_prices
data:
  fuel: diesel_a
response_variable: prices
```

Cada elemento de `stations` tiene `name`, `station_id`, `address`, `municipality` y `open`, más `price` si eliges combustible o `prices` con todos si no. Con descuento, también `discounted_price` o `discounted_prices`.

## Ejemplos

Avisar cuando el gasóleo baje de 1,50 €/L:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.repsol_madrid_gasoleo_a
    below: 1.5
actions:
  - action: notify.mobile_app_telefono
    data:
      message: "Gasóleo A a {{ states('sensor.repsol_madrid_gasoleo_a') }} €/L"
```

Decir cuál es la gasolinera abierta más barata:

```yaml
sequence:
  - action: geoportal_gasolineras.get_prices
    data:
      fuel: diesel_a
    response_variable: prices
  - action: notify.mobile_app_telefono
    data:
      message: >
        {% set barata = prices.stations | selectattr('open') | first %}
        {{ barata.name }}: {{ barata.price }} €/L
```

Para ver si un precio sube o baja, usa los ayudantes **Estadísticas** (por ejemplo, el cambio en 7 días) o **Tendencia**, en **Ajustes** > **Dispositivos y servicios** > **Ayudantes**.

## Datos

Se consultan cada 30 minutos, con una petición por gasolinera y otra por zona y combustible, todas a la vez. Muchas gasolineras cambian el precio varias veces al día, sobre todo a medianoche y por la mañana. Si el Geoportal falla, se mantienen los últimos precios hasta 3 horas y se vuelve a intentar cada 5 minutos.

## Limitaciones

- Los datos salen del servicio interno de la web del Geoportal, que no está documentado y puede cambiar sin aviso.
- Algunas gasolineras publican horarios que no se entienden, como «L: 24H»; su sensor **Abierta** queda desconocido.
- Las zonas solo cuentan gasolineras de venta al público.

## Problemas

- **No se puede conectar**: la web del Geoportal a veces va lenta o se cae. Se mantienen los últimos precios hasta 3 horas y se vuelve a intentar cada 5 minutos.
- **Una gasolinera ya no aparece**: si cierra o deja de publicar precios, tras varias actualizaciones sale un aviso en **Ajustes** > **Sistema** > **Reparaciones** para borrarla.
- **Un sensor de precio no está disponible**: la gasolinera ha dejado de vender ese combustible.

¿Algo más? Abre una [incidencia](https://github.com/jjprz/home-assistant-geoportal-gasolineras/issues).

## Desinstalar

Borra la integración desde **Ajustes** > **Dispositivos y servicios**. Para quitar una sola gasolinera o zona, usa **Eliminar** en su menú.

## Créditos

Datos: Geoportal Gasolineras. El logo es el del Geoportal Gasolineras. Esta integración no está vinculada al Geoportal Gasolineras. Librería: [aioprecioscarburantes](https://github.com/jjprz/aioprecioscarburantes).
