# Prezos dos carburantes de España

[Castellano](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.md) · [English](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.en.md) · [Català](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.ca.md) · **Galego** · [Euskara](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.eu.md)

[![Versión](https://img.shields.io/github/v/release/jjprz/home-assistant-geoportal-gasolineras?label=versi%C3%B3n)](https://github.com/jjprz/home-assistant-geoportal-gasolineras/releases)
[![Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)
[![Licenza](https://img.shields.io/github/license/jjprz/home-assistant-geoportal-gasolineras?label=licenza)](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/LICENSE)

Integración de Home Assistant cos prezos de **todas as gasolineiras de España**, do [Geoportal Gasolineras](https://geoportalgasolineras.es), a web onde cada gasolineira está obrigada a publicalos. Sen contas nin claves.

![Gasolineiras de Madrid, unha con desconto, e unha zona de 5 km](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/cards-gl.png)

## Que podes facer

- **As túas gasolineiras**: o prezo de cada combustible e se agora está aberta, segundo o seu horario.
- **Zonas**: o prezo mínimo, o medio e a gasolineira máis barata dun concello ou a certa distancia dun lugar.
- **De viaxe**: unha zona que segue o teu móbil e che di onde repostar máis barato alí onde esteas.
- **Descontos**: o prezo que pagas de verdade coa túa tarxeta de fidelización.
- **Cooperativas**: tamén as gasolineiras que só venden a socios ou frotas.
- **Mapa**: as túas gasolineiras na tarxeta de mapa, cun marcador por gasolineira.
- **Automatizacións**: a acción `get_prices` e avisos cando baixa o prezo ou pecha unha gasolineira.

Está en galego, castelán, catalán, éuscaro e inglés.

![Mapa con gasolineiras de Madrid](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/map-gl.png)

## Instalación

Precisa Home Assistant 2025.9 ou posterior. Desde a 2026.11 instálase desde o Marketplace; en versións anteriores, desde HACS.

<!-- ha-marketplace:exclude-start -->
[![Abrir no Marketplace do teu Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)

1. En Home Assistant, vai a **Axustes** > **Marketplace**.
2. Busca **Spain fuel prices** e instálaa. Se aínda non aparece, engade este repositorio pola súa ligazón: `https://github.com/jjprz/home-assistant-geoportal-gasolineras`.
3. Reinicia Home Assistant.
<!-- ha-marketplace:exclude-end -->

Despois engádea con este botón, ou desde **Axustes** > **Dispositivos e servizos** > **Engadir integración**, buscando **Spain fuel prices**:

[![Engadir a integración ao teu Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=geoportal_gasolineras)

Créase unha soa entrada, e dentro engades as túas gasolineiras e zonas.

## Gasolineiras

Na páxina da integración, preme **Engadir gasolineira** e escolle como atopala:

- **Escoller dunha lista**: provincia, concello e gasolineira.
- **Preto de casa**: unha provincia e unha distancia; saen da máis próxima á máis afastada.
- **Escribir o código**: búscaa no mapa do [Geoportal Gasolineras](https://geoportalgasolineras.es) e abre a súa ficha; o código é o número do enderezo da páxina.

Cada gasolineira é un dispositivo, por exemplo «Repsol Madrid», con:

- **Un sensor de prezo por combustible**, en €/L (€/kg para o gas natural, o biogás, o hidróxeno e o amoníaco).
- **Aberta**: segundo o horario publicado, cambia á hora exacta de abrir e pechar. Queda descoñecida se o horario non se entende.

En **Reconfigurar**, no seu menú, podes:

- Cambiarlle o nome.
- **Escoller os combustibles** que teñen sensor. Por defecto, todos os que vende, tamén os que comece a vender.
- **Amosala no mapa**. Só un sensor leva a localización, o do primeiro combustible ou o que escollas en **Combustible no mapa**, para que saia un único marcador.
- Pór un **desconto**, en céntimos por litro, en porcentaxe ou os dous (primeiro a porcentaxe). Engádese un sensor **… con desconto** por cada combustible, agás o AdBlue, co prezo que pagas. Os sensores normais seguen co prezo do surtidor.

## Zonas

Unha zona compara un ou varios combustibles nas gasolineiras **de venda ao público** dunha área. Preme **Engadir zona** e escolle:

- **Nun concello**: provincia, concello e combustibles.
- **Por distancia**: combustibles, distancia e lugar (por defecto, a túa casa). En **Seguir a** podes escoller unha persoa ou un dispositivo, como o teu móbil, e a zona móvese con el. Actualízase cada 30 minutos e tamén cando se move unha cuarta parte da distancia, como moito cada 5 minutos.

Por cada combustible ten **Prezo mínimo**, **Prezo medio** e **Gasolineira máis barata**, que leva como atributos o seu código, o seu prezo, cantas gasolineiras se comparan e, nas zonas por distancia, a cantos km está. Se a zona ten varios combustibles, cada sensor leva o seu no nome, por exemplo **Prezo mínimo de Gasoleo A**.

En **Reconfigurar** podes cambiar o nome, os combustibles e a distancia.

## Acción `get_prices`

Devolve os prezos das túas gasolineiras. Se escolles un combustible, só as que o venden, da máis barata á máis cara (contando o seu desconto).

```yaml
action: geoportal_gasolineras.get_prices
data:
  fuel: diesel_a
response_variable: prices
```

Cada elemento de `stations` ten `name`, `station_id`, `address`, `municipality` e `open`, máis `price` se escolles combustible ou `prices` con todos se non. Con desconto, tamén `discounted_price` ou `discounted_prices`.

## Exemplos

Avisar cando o gasóleo baixe de 1,50 €/L:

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

Dicir cal é a gasolineira aberta máis barata:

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

Para ver se un prezo sobe ou baixa, usa os axudantes **Estatísticas** (por exemplo, o cambio en 7 días) ou **Tendencia**, en **Axustes** > **Dispositivos e servizos** > **Axudantes**.

## Datos

Consúltanse cada 30 minutos, cunha petición por gasolineira e outra por zona e combustible, todas á vez. Moitas gasolineiras cambian o prezo varias veces ao día, sobre todo á medianoite e pola mañá. Se o Geoportal falla, mantéñense os últimos prezos ata 3 horas e vólvese tentar cada 5 minutos.

## Limitacións

- Os datos saen do servizo interno da web do Geoportal, que non está documentado e pode cambiar sen aviso.
- Algunhas gasolineiras publican horarios que non se entenden, como «L: 24H»; o seu sensor **Aberta** queda descoñecido.
- As zonas só contan gasolineiras de venda ao público.

## Problemas

- **Non se pode conectar**: a web do Geoportal ás veces vai lenta ou cae. Mantéñense os últimos prezos ata 3 horas e vólvese tentar cada 5 minutos.
- **Unha gasolineira xa non aparece**: se pecha ou deixa de publicar prezos, tras varias actualizacións sae un aviso en **Axustes** > **Sistema** > **Reparacións** para borrala.
- **Un sensor de prezo non está dispoñible**: a gasolineira deixou de vender ese combustible.

Algo máis? Abre unha [incidencia](https://github.com/jjprz/home-assistant-geoportal-gasolineras/issues).

## Desinstalar

Borra a integración desde **Axustes** > **Dispositivos e servizos**. Para quitar unha soa gasolineira ou zona, usa **Eliminar** no seu menú.

## Créditos

Datos: Geoportal Gasolineras. O logotipo é o do Geoportal Gasolineras. Esta integración non está vinculada ao Geoportal Gasolineras. Biblioteca: [aioprecioscarburantes](https://github.com/jjprz/aioprecioscarburantes).
