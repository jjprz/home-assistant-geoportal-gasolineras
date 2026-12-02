# Precios de carburantes de España (Geoportal Gasolineras)

[Read in English](README.md)

Integración de Home Assistant con los precios de las gasolineras de España. Usa los datos oficiales del Ministerio, los mismos que muestra la web [Geoportal Gasolineras](https://geoportalgasolineras.es). Todas las gasolineras de España tienen que comunicar sus precios al Ministerio. No hace falta cuenta ni clave.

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

- **Elegir de una lista**: provincia, municipio y gasolinera.
- **Cerca de casa**: una provincia y una distancia; salen las gasolineras a esa distancia de tu casa, de la más cercana a la más lejana.
- **Escribir el código**: las gasolineras que solo venden a socios o flotas, como las cooperativas, solo se pueden añadir así. El código es el número del final de la dirección de la ficha de la gasolinera en la web del Geoportal.

Cada gasolinera es un dispositivo con su marca y su municipio, por ejemplo «Repsol La Roda de Andalucía». Para cambiarle el nombre o mostrarla en el mapa, usa **Reconfigurar** en su menú.

## Añadir una zona

Una zona compara el precio de un combustible en todas las gasolineras de un municipio. Pulsa **Añadir zona** y elige provincia, municipio y combustible.

## Entidades

Cada gasolinera tiene:

- **Sensores de precio**: uno por cada combustible que vende, en €/L (€/kg para gas natural, biogás, hidrógeno y amoniaco). Los combustibles nuevos se añaden solos.
- **Abierta**: encendido mientras la gasolinera está abierta según su horario publicado. Cambia a la hora exacta de abrir y cerrar. Desconocido si el horario no se entiende.
- **Precios actualizados** (diagnóstico): cuándo publicó los precios el Ministerio. No existe para las añadidas por código.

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

Consulta cada 30 minutos, que es cada cuánto publica el Ministerio, con una petición por municipio aunque tengas varias gasolineras y zonas en él. Las añadidas por código se leen una a una de la web del Geoportal. Si el servicio del Ministerio se cae, las gasolineras de los municipios afectados también se leen una a una de la web del Geoportal hasta que vuelve; mientras tanto, las zonas y **Precios actualizados** no están disponibles.

## Limitaciones

- Las gasolineras que solo venden a socios o flotas no están en los datos abiertos del Ministerio. Si las añades por código, los datos salen del servicio interno de la web del Geoportal, que no está documentado y puede cambiar.
- Algunas gasolineras publican horarios que no se entienden, como «L: 24H»; su sensor **Abierta** queda desconocido.
- Las zonas solo incluyen gasolineras de venta al público.
- A veces el servidor del Ministerio solo acepta un cifrado antiguo (AES256-GCM-SHA384). Entonces la integración reintenta con él, solo para ese servidor.

## Problemas

- **No se puede conectar**: el servicio del Ministerio a veces va lento o se cae. Se vuelve a intentar en la siguiente actualización.
- **Una gasolinera ya no aparece**: si cierra o deja de publicar precios, tras varias actualizaciones fallidas sale un aviso en **Ajustes** > **Sistema** > **Reparaciones** para borrarla.
- **Un sensor de precio no está disponible**: la gasolinera ha dejado de vender ese combustible.

## Desinstalar

Borra la integración desde **Ajustes** > **Dispositivos y servicios**. Para quitar una sola gasolinera o zona, usa **Eliminar** en su menú.

## Créditos

Datos: Ministerio para la Transición Ecológica (Geoportal Gasolineras). El logo es el del Geoportal Gasolineras. Esta integración no está vinculada al Ministerio. Librería: [aioprecioscarburantes](https://github.com/jjprz/aioprecioscarburantes).
