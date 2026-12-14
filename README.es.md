# Precios de carburantes de España (Geoportal Gasolineras)

[Read in English](README.md)

Integración de Home Assistant con los precios de las gasolineras de España. Lee los precios de la web [Geoportal Gasolineras](https://geoportalgasolineras.es), donde todas las gasolineras de España tienen que publicarlos. No hace falta cuenta ni clave.

Sirve para:

- Saber el precio de tus gasolineras de siempre y si están abiertas.
- Encontrar la gasolinera más barata de tu pueblo.
- Recibir un aviso cuando baje el precio de tu combustible.

![Dos gasolineras, una con descuento, y una zona a 15 km de casa](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/screenshot-es.png)

## Instalación

Necesita Home Assistant 2026.11 o posterior.

<!-- ha-marketplace:exclude-start -->
[![Abrir en el Marketplace de tu Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)

1. En Home Assistant, ve a **Ajustes** > **Marketplace**.
2. Busca **Spain fuel prices** e instálala. Si todavía no aparece, añade este repositorio por su enlace: `https://github.com/jjprz/home-assistant-geoportal-gasolineras`.
3. Reinicia Home Assistant.
<!-- ha-marketplace:exclude-end -->

Después añádela con este botón, o ve a **Ajustes** > **Dispositivos y servicios** > **Añadir integración** y busca **Spain fuel prices**:

[![Añadir la integración a tu Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=geoportal_gasolineras)

Se crea una sola entrada; dentro añades tus gasolineras y zonas.

## Añadir una gasolinera

En la página de la integración, pulsa **Añadir gasolinera** y elige cómo buscarla:

- **Elegir de una lista**: provincia, municipio y gasolinera. También salen las que solo venden a socios o flotas, como las cooperativas.
- **Cerca de casa**: una provincia y una distancia; salen las gasolineras a esa distancia de tu casa, de la más cercana a la más lejana.
- **Escribir el código**: busca la gasolinera en el mapa del [Geoportal Gasolineras](https://geoportalgasolineras.es) y abre su ficha; el código es el número que aparece en la dirección de la página.

Cada gasolinera es un dispositivo con su marca y su municipio, por ejemplo «Repsol La Roda de Andalucía». Para cambiarle el nombre, mostrarla en el mapa o elegir qué combustibles tienen sensor, usa **Reconfigurar** en su menú. En el mapa cada gasolinera tiene un solo marcador: el sensor de su primer combustible, o del que elijas en **Combustible en el mapa**. Por defecto tienen sensor todos los que vende, también los que empiece a vender más adelante.

### Descuentos

Si tienes descuento en una gasolinera, por ejemplo con una tarjeta de fidelización, ponlo en **Reconfigurar**: en céntimos por litro, en porcentaje o los dos (primero se aplica el porcentaje). Se añade entonces un sensor **… con descuento** por cada combustible (no para el AdBlue), con el precio que pagas. Los sensores normales siguen mostrando el precio del surtidor, y las zonas comparan esos. Si quitas el descuento, se borran estos sensores. La acción `get_prices` también devuelve los precios con descuento y ordena por ellos.

## Añadir una zona

Una zona compara los precios de uno o varios combustibles en las gasolineras de venta al público de un área. Pulsa **Añadir zona** y elige:

- **En un municipio**: provincia, municipio y combustibles.
- **Por distancia**: los combustibles, una distancia y un sitio (por defecto, tu casa). Para seguir a alguien o a un dispositivo, como tu móvil en un viaje, elígelo en **Seguir a**: la zona se mueve con él. Se actualiza cada 30 minutos y también cuando se mueve una cuarta parte de la distancia, como mucho cada 5 minutos.

## Entidades

Cada gasolinera tiene:

- **Sensores de precio**: uno por cada combustible que vende, en €/L (€/kg para gas natural, biogás, hidrógeno y amoniaco). Los combustibles nuevos se añaden solos.
- **Abierta**: encendido mientras la gasolinera está abierta según su horario publicado. Cambia a la hora exacta de abrir y cerrar. Desconocido si el horario no se entiende.

Para cambiarle el nombre, los combustibles o la distancia, usa **Reconfigurar** en su menú.

Cada zona tiene, por cada combustible, **Precio mínimo**, **Precio medio** y **Gasolinera más barata** (con el combustible en el nombre si la zona tiene varios, como **Precio mínimo de Gasoleo A**) (con su código, el precio, cuántas gasolineras se comparan y, en las zonas por distancia, a cuántos km está, como atributos).

## Acción `geoportal_gasolineras.get_prices`

Devuelve los precios de tus gasolineras. Si eliges un combustible, solo las que lo venden, de más barata a más cara.

```yaml
action: geoportal_gasolineras.get_prices
data:
  fuel: diesel_a
response_variable: prices
```

Cada elemento de `stations` tiene `name`, `station_id`, `address`, `municipality` y `open`, más `price` si eliges combustible, o `prices` con todos si no. Las gasolineras con descuento tienen además `discounted_price` o `discounted_prices`.

## Ejemplos

Avisar cuando el gasóleo esté barato:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.repsol_la_roda_de_andalucia_gasoleo_a
    below: 1.5
actions:
  - action: notify.mobile_app_telefono
    data:
      message: "El gasóleo A está a {{ states('sensor.repsol_la_roda_de_andalucia_gasoleo_a') }} €/L"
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

Para seguir la tendencia de un precio usa los ayudantes de Home Assistant: **Estadísticas** (por ejemplo, cuánto ha cambiado en los últimos 7 días) o **Tendencia** (se enciende mientras el precio sube o baja). Se crean en **Ajustes** > **Dispositivos y servicios** > **Ayudantes**.

## Actualización de datos

Consulta cada 30 minutos, con una petición por gasolinera y otra por zona, todas a la vez.

## Limitaciones

- Los datos salen del servicio interno de la web del Geoportal, que no está documentado y puede cambiar sin aviso.
- Algunas gasolineras publican horarios que no se entienden, como «L: 24H»; su sensor **Abierta** queda desconocido.
- Las zonas solo incluyen gasolineras de venta al público.

## Problemas

- **No se puede conectar**: la web del Geoportal a veces va lenta o se cae. Se vuelve a intentar en la siguiente actualización.
- **Una gasolinera ya no aparece**: si cierra o deja de publicar precios, tras varias actualizaciones fallidas sale un aviso en **Ajustes** > **Sistema** > **Reparaciones** para borrarla.
- **Un sensor de precio no está disponible**: la gasolinera ha dejado de vender ese combustible.

## Desinstalar

Borra la integración desde **Ajustes** > **Dispositivos y servicios**. Para quitar una sola gasolinera o zona, usa **Eliminar** en su menú.

## Créditos

Datos: Geoportal Gasolineras. El logo es el del Geoportal Gasolineras. Esta integración no está vinculada al Geoportal Gasolineras. Librería: [aioprecioscarburantes](https://github.com/jjprz/aioprecioscarburantes).
