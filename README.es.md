# Precios de carburantes de España (Geoportal Gasolineras)

[Read in English](README.md)

Integración de Home Assistant con los precios de las gasolineras de España. Lee los precios de la web [Geoportal Gasolineras](https://geoportalgasolineras.es), donde todas las gasolineras de España tienen que publicarlos. No hace falta cuenta ni clave.

Sirve para:

- Saber el precio de tus gasolineras de siempre y si están abiertas.
- Encontrar la gasolinera más barata de tu pueblo.
- Recibir un aviso cuando baje el precio de tu combustible.

## Instalación

Necesita Home Assistant 2026.11 o posterior.

[![Abrir en el Marketplace de tu Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)

1. En Home Assistant, ve a **Ajustes** > **Marketplace**.
2. Busca **Spain fuel prices** e instálala. Si todavía no aparece, añade este repositorio por su enlace: `https://github.com/jjprz/home-assistant-geoportal-gasolineras`.
3. Reinicia Home Assistant.

Después ve a **Ajustes** > **Dispositivos y servicios** > **Añadir integración** y busca **Spain fuel prices**. Se crea una sola entrada; dentro añades tus gasolineras y zonas.

## Añadir una gasolinera

En la página de la integración, pulsa **Añadir gasolinera** y elige cómo buscarla:

- **Elegir de una lista**: provincia, municipio y gasolinera. También salen las que solo venden a socios o flotas, como las cooperativas.
- **Cerca de casa**: una provincia y una distancia; salen las gasolineras a esa distancia de tu casa, de la más cercana a la más lejana.
- **Escribir el código**: el código es el número del final de la dirección de la ficha de la gasolinera en la web del Geoportal.

Cada gasolinera es un dispositivo con su marca y su municipio, por ejemplo «Repsol La Roda de Andalucía». Para cambiarle el nombre o mostrarla en el mapa, usa **Reconfigurar** en su menú.

### Descuentos

Si tienes descuento en una gasolinera, por ejemplo con una tarjeta de fidelización, ponlo en **Reconfigurar**: en céntimos por litro, en porcentaje o los dos (primero se aplica el porcentaje). Se añade entonces un sensor **… con descuento** por cada combustible, con el precio que pagas. Los sensores normales siguen mostrando el precio del surtidor, y las zonas comparan esos. Si quitas el descuento, se borran estos sensores. La acción `get_prices` también devuelve los precios con descuento y ordena por ellos.

## Añadir una zona

Una zona compara el precio de un combustible en todas las gasolineras de un municipio. Pulsa **Añadir zona** y elige provincia, municipio y combustible.

## Entidades

Cada gasolinera tiene:

- **Sensores de precio**: uno por cada combustible que vende, en €/L (€/kg para gas natural, biogás, hidrógeno y amoniaco). Los combustibles nuevos se añaden solos.
- **Abierta**: encendido mientras la gasolinera está abierta según su horario publicado. Cambia a la hora exacta de abrir y cerrar. Desconocido si el horario no se entiende.

Cada zona tiene **Precio mínimo**, **Precio medio** y **Gasolinera más barata** (con su código, el precio y cuántas gasolineras se comparan como atributos).

## Acción `geoportal_gasolineras.get_prices`

Devuelve los precios de tus gasolineras. Si eliges un combustible, solo las que lo venden, de más barata a más cara.

```yaml
action: geoportal_gasolineras.get_prices
data:
  fuel: diesel_a
response_variable: prices
```

Cada elemento de `stations` tiene `name`, `station_id`, `address`, `municipality` y `open`, más `price` si eliges combustible, o `prices` con todos si no.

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
