# Preus dels carburants d'Espanya

[Castellano](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.md) · [English](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.en.md) · **Català** · [Galego](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.gl.md) · [Euskara](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.eu.md)

[![Versió](https://img.shields.io/github/v/release/jjprz/home-assistant-geoportal-gasolineras?label=versi%C3%B3)](https://github.com/jjprz/home-assistant-geoportal-gasolineras/releases)
[![Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)
[![Llicència](https://img.shields.io/github/license/jjprz/home-assistant-geoportal-gasolineras?label=llic%C3%A8ncia)](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/LICENSE)

Integració de Home Assistant amb els preus de **totes les benzineres d'Espanya**, del [Geoportal Gasolineras](https://geoportalgasolineras.es), el web on cada benzinera està obligada a publicar-los. Sense comptes ni claus.

![Benzineres de Madrid, una amb descompte, i una zona de 5 km](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/cards-ca.png)

## Què pots fer

- **Les teves benzineres**: el preu de cada combustible i si ara està oberta, segons el seu horari.
- **Zones**: el preu mínim, el mitjà i la benzinera més barata d'un municipi o a una certa distància d'un lloc.
- **De viatge**: una zona que segueix el teu mòbil i et diu on posar benzina més barat allà on siguis.
- **Descomptes**: el preu que pagues de veritat amb la teva targeta de fidelització.
- **Cooperatives**: també les benzineres que només venen a socis o flotes.
- **Mapa**: les teves benzineres a la targeta de mapa, amb un marcador per benzinera.
- **Automatitzacions**: l'acció `get_prices` i avisos quan baixa el preu o tanca una benzinera.

Està en català, castellà, gallec, basc i anglès.

![Mapa amb benzineres de Madrid](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/map-ca.png)

## Instal·lació

Cal Home Assistant 2025.9 o posterior. Des de la 2026.11 s'instal·la des del Marketplace; en versions anteriors, des de HACS.

<!-- ha-marketplace:exclude-start -->
[![Obre al Marketplace del teu Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)

1. A Home Assistant, ves a **Configuració** > **Marketplace**.
2. Cerca **Spain fuel prices** i instal·la-la. Si encara no hi surt, afegeix aquest repositori pel seu enllaç: `https://github.com/jjprz/home-assistant-geoportal-gasolineras`.
3. Reinicia Home Assistant.
<!-- ha-marketplace:exclude-end -->

Després afegeix-la amb aquest botó, o des de **Configuració** > **Dispositius i serveis** > **Afegeix integració**, cercant **Spain fuel prices**:

[![Afegeix la integració al teu Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=geoportal_gasolineras)

Es crea una sola entrada, i dins hi afegeixes les benzineres i les zones.

## Benzineres

A la pàgina de la integració, prem **Afegeix benzinera** i tria com trobar-la:

- **Tria d'una llista**: província, municipi i benzinera.
- **A prop de casa**: una província i una distància; surten de la més propera a la més llunyana.
- **Escriu el codi**: cerca-la al mapa del [Geoportal Gasolineras](https://geoportalgasolineras.es) i obre'n la fitxa; el codi és el número de l'adreça de la pàgina.

Cada benzinera és un dispositiu, per exemple «Repsol Madrid», amb:

- **Un sensor de preu per combustible**, en €/L (€/kg per al gas natural, el biogàs, l'hidrogen i l'amoníac).
- **Oberta**: segons l'horari publicat, canvia a l'hora exacta d'obrir i tancar. Queda desconeguda si l'horari no s'entén.

A **Reconfigura**, al seu menú, pots:

- Canviar-ne el nom.
- **Triar els combustibles** que tenen sensor. Per defecte, tots els que ven, també els que comenci a vendre.
- **Mostrar-la al mapa**. Només un sensor porta la ubicació, el del primer combustible o el que triïs a **Combustible al mapa**, perquè surti un sol marcador.
- Posar un **descompte**, en cèntims per litre, en percentatge o tots dos (primer el percentatge). S'afegeix un sensor **… amb descompte** per cada combustible, excepte l'AdBlue, amb el preu que pagues. Els sensors normals continuen amb el preu del sortidor.

## Zones

Una zona compara un o diversos combustibles a les benzineres **de venda al públic** d'una àrea. Prem **Afegeix zona** i tria:

- **En un municipi**: província, municipi i combustibles.
- **Per distància**: combustibles, distància i lloc (per defecte, casa teva). A **Segueix** pots triar una persona o un dispositiu, com el teu mòbil, i la zona es mou amb ell. S'actualitza cada 30 minuts i també quan es mou una quarta part de la distància, com a molt cada 5 minuts.

Per cada combustible té **Preu mínim**, **Preu mitjà** i **Benzinera més barata**, que porta com a atributs el seu codi, el seu preu, quantes benzineres es comparen i, a les zones per distància, a quants km és. Si la zona té diversos combustibles, cada sensor porta el seu al nom, per exemple **Preu mínim de Gasoleo A**.

A **Reconfigura** pots canviar el nom, els combustibles i la distància.

## Acció `get_prices`

Retorna els preus de les teves benzineres. Si tries un combustible, només les que el venen, de la més barata a la més cara (comptant-ne el descompte).

```yaml
action: geoportal_gasolineras.get_prices
data:
  fuel: diesel_a
response_variable: prices
```

Cada element de `stations` té `name`, `station_id`, `address`, `municipality` i `open`, més `price` si tries combustible o `prices` amb tots si no. Amb descompte, també `discounted_price` o `discounted_prices`.

## Exemples

Avisar quan el gasoil baixi d'1,50 €/L:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.repsol_madrid_gasoil_a
    below: 1.5
actions:
  - action: notify.mobile_app_telefon
    data:
      message: "Gasoil A a {{ states('sensor.repsol_madrid_gasoil_a') }} €/L"
```

Dir quina és la benzinera oberta més barata:

```yaml
sequence:
  - action: geoportal_gasolineras.get_prices
    data:
      fuel: diesel_a
    response_variable: prices
  - action: notify.mobile_app_telefon
    data:
      message: >
        {% set barata = prices.stations | selectattr('open') | first %}
        {{ barata.name }}: {{ barata.price }} €/L
```

Per veure si un preu puja o baixa, fes servir els ajudants **Estadístiques** (per exemple, el canvi en 7 dies) o **Tendència**, a **Configuració** > **Dispositius i serveis** > **Ajudants**.

## Dades

Es consulten cada 30 minuts, amb una petició per benzinera i una altra per zona i combustible, totes alhora. Moltes benzineres canvien el preu diverses vegades al dia, sobretot a mitjanit i al matí. Si el Geoportal falla, es mantenen els últims preus fins a 3 hores i es torna a provar cada 5 minuts.

## Limitacions

- Les dades surten del servei intern del web del Geoportal, que no està documentat i pot canviar sense avís.
- Algunes benzineres publiquen horaris que no s'entenen, com «L: 24H»; el seu sensor **Oberta** queda desconegut.
- Les zones només compten benzineres de venda al públic.

## Problemes

- **No es pot connectar**: el web del Geoportal de vegades va lent o cau. Es mantenen els últims preus fins a 3 hores i es torna a provar cada 5 minuts.
- **Una benzinera ja no apareix**: si tanca o deixa de publicar preus, després de diverses actualitzacions surt un avís a **Configuració** > **Sistema** > **Reparacions** per esborrar-la.
- **Un sensor de preu no està disponible**: la benzinera ha deixat de vendre aquest combustible.

Alguna cosa més? Obre una [incidència](https://github.com/jjprz/home-assistant-geoportal-gasolineras/issues).

## Desinstal·lar

Esborra la integració des de **Configuració** > **Dispositius i serveis**. Per treure una sola benzinera o zona, fes servir **Suprimeix** al seu menú.

## Crèdits

Dades: Geoportal Gasolineras. El logotip és el del Geoportal Gasolineras. Aquesta integració no està vinculada al Geoportal Gasolineras. Biblioteca: [aioprecioscarburantes](https://github.com/jjprz/aioprecioscarburantes).
