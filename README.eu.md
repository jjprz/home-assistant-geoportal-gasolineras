# Espainiako erregaien prezioak

[Castellano](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.md) · [English](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.en.md) · [Català](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.ca.md) · [Galego](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/README.gl.md) · **Euskara**

[![Bertsioa](https://img.shields.io/github/v/release/jjprz/home-assistant-geoportal-gasolineras?label=bertsioa)](https://github.com/jjprz/home-assistant-geoportal-gasolineras/releases)
[![Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)
[![Lizentzia](https://img.shields.io/github/license/jjprz/home-assistant-geoportal-gasolineras?label=lizentzia)](https://github.com/jjprz/home-assistant-geoportal-gasolineras/blob/main/LICENSE)

Home Assistant-erako integrazioa, **Espainiako gasolindegi guztien** prezioekin. [Geoportal Gasolineras](https://geoportalgasolineras.es) webgunetik hartzen dira; gasolindegi guztiek bertan argitaratu behar dituzte. Ez da konturik ez gakorik behar.

![Madrilgo gasolindegiak, bat deskontuarekin, eta 5 km-ko eremu bat](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/cards-eu.png)

## Zer egin dezakezu

- **Zure gasolindegiak**: erregai bakoitzaren prezioa eta orain irekita dagoen, ordutegiaren arabera.
- **Eremuak**: udalerri bateko edo leku batetik distantzia jakin bateko prezio minimoa, batez bestekoa eta gasolindegirik merkeena.
- **Bidaian**: zure mugikorra jarraitzen duen eremu bat, zauden lekuan merkeen non hornitu esaten dizuna.
- **Deskontuak**: zure fidelizazio-txartelarekin benetan ordaintzen duzun prezioa.
- **Kooperatibak**: bazkideei edo flotei bakarrik saltzen dieten gasolindegiak ere bai.
- **Mapa**: zure gasolindegiak mapa-txartelean, gasolindegi bakoitzeko markatzaile bat.
- **Automatizazioak**: `get_prices` ekintza eta abisuak prezioa jaistean edo gasolindegi bat ixtean.

Euskaraz, gaztelaniaz, katalanez, galizieraz eta ingelesez dago.

![Madrilgo gasolindegiak dituen mapa](https://raw.githubusercontent.com/jjprz/home-assistant-geoportal-gasolineras/main/images/map-eu.png)

## Instalazioa

Home Assistant 2025.9 edo berriagoa behar du. 2026.11 bertsiotik aurrera Marketplace-tik instalatzen da; aurreko bertsioetan, HACS-etik.

<!-- ha-marketplace:exclude-start -->
[![Ireki zure Home Assistant-eko Marketplace-n](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jjprz&repository=home-assistant-geoportal-gasolineras&category=integration)

1. Home Assistant-en, joan **Ezarpenak** > **Marketplace** atalera.
2. Bilatu **Spain fuel prices** eta instalatu. Oraindik agertzen ez bada, gehitu biltegi hau bere estekaren bidez: `https://github.com/jjprz/home-assistant-geoportal-gasolineras`.
3. Berrabiarazi Home Assistant.
<!-- ha-marketplace:exclude-end -->

Ondoren, gehitu botoi honekin, edo **Ezarpenak** > **Gailuak eta zerbitzuak** > **Gehitu integrazioa** ataletik, **Spain fuel prices** bilatuz:

[![Gehitu integrazioa zure Home Assistant-era](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=geoportal_gasolineras)

Sarrera bakarra sortzen da, eta bertan gehitzen dituzu zure gasolindegiak eta eremuak.

## Gasolindegiak

Integrazioaren orrian, sakatu **Gehitu gasolindegia** eta aukeratu nola aurkitu:

- **Aukeratu zerrenda batetik**: probintzia, udalerria eta gasolindegia.
- **Etxetik gertu**: probintzia bat eta distantzia bat; hurbilenetik urrunenera agertzen dira.
- **Idatzi kodea**: bilatu [Geoportal Gasolineras](https://geoportalgasolineras.es) mapan eta ireki bere fitxa; kodea orriaren helbideko zenbakia da.

Gasolindegi bakoitza gailu bat da, adibidez «Repsol Madrid», honekin:

- **Erregai bakoitzeko prezio-sentsore bat**, €/L-tan (€/kg gas naturalerako, biogaserako, hidrogenorako eta amoniakorako).
- **Irekita**: argitaratutako ordutegiaren arabera, irekitzeko eta ixteko ordu zehatzean aldatzen da. Ezezaguna geratzen da ordutegia ulertzen ez bada.

Bere menuko **Birkonfiguratu** atalean, hau egin dezakezu:

- Izena aldatu.
- Sentsorea duten **erregaiak aukeratu**. Lehenespenez, saltzen dituen guztiak, saltzen hasten direnak ere bai.
- **Mapan erakutsi**. Sentsore bakar batek darama kokapena, lehenengo erregaiarenak edo **Mapako erregaia** atalean aukeratutakoak, markatzaile bakarra egon dadin.
- **Deskontu** bat jarri, litroko zentimotan, ehunekotan edo bietan (ehunekoa lehenik). Erregai bakoitzeko **… deskontuarekin** sentsore bat gehitzen da, AdBlue izan ezik, ordaintzen duzun prezioarekin. Sentsore arruntek hornigailuko prezioa erakusten jarraitzen dute.

## Eremuak

Eremu batek erregai bat edo gehiago konparatzen ditu area bateko **jendaurrean saltzen duten** gasolindegietan. Sakatu **Gehitu eremua** eta aukeratu:

- **Udalerri batean**: probintzia, udalerria eta erregaiak.
- **Distantziaren arabera**: erregaiak, distantzia eta lekua (lehenespenez, zure etxea). **Jarraitu** atalean pertsona bat edo gailu bat aukera dezakezu, zure mugikorra adibidez, eta eremua harekin mugitzen da. 30 minuturo eguneratzen da, eta baita distantziaren laurdena mugitzen denean ere, gehienez 5 minuturo.

Erregai bakoitzeko **Prezio minimoa**, **Batez besteko prezioa** eta **Gasolindegirik merkeena** ditu; azken honek atributu gisa ditu bere kodea, bere prezioa, zenbat gasolindegi konparatzen diren eta, distantziako eremuetan, zenbat km-ra dagoen. Eremuak erregai bat baino gehiago baditu, sentsore bakoitzak bere erregaia darama izenean, adibidez **Gasoleo A: prezio minimoa**.

**Birkonfiguratu** atalean izena, erregaiak eta distantzia alda ditzakezu.

## `get_prices` ekintza

Zure gasolindegien prezioak itzultzen ditu. Erregai bat aukeratzen baduzu, hura saltzen dutenak bakarrik, merkeenetik garestienera (deskontua kontuan hartuta).

```yaml
action: geoportal_gasolineras.get_prices
data:
  fuel: diesel_a
response_variable: prices
```

`stations` zerrendako elementu bakoitzak `name`, `station_id`, `address`, `municipality` eta `open` ditu, gehi `price` erregaia aukeratzen baduzu edo `prices` guztiekin bestela. Deskontuarekin, baita `discounted_price` edo `discounted_prices` ere.

## Adibideak

Abisatu gasolioa 1,50 €/L-tik behera jaisten denean:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.repsol_madrid_a_gasolioa
    below: 1.5
actions:
  - action: notify.mobile_app_telefonoa
    data:
      message: "A gasolioa {{ states('sensor.repsol_madrid_a_gasolioa') }} €/L"
```

Esan zein den irekita dagoen gasolindegirik merkeena:

```yaml
sequence:
  - action: geoportal_gasolineras.get_prices
    data:
      fuel: diesel_a
    response_variable: prices
  - action: notify.mobile_app_telefonoa
    data:
      message: >
        {% set merkeena = prices.stations | selectattr('open') | first %}
        {{ merkeena.name }}: {{ merkeena.price }} €/L
```

Prezio bat igotzen edo jaisten ari den ikusteko, erabili **Estatistikak** (adibidez, 7 egunetako aldaketa) edo **Joera** laguntzaileak, **Ezarpenak** > **Gailuak eta zerbitzuak** > **Laguntzaileak** atalean.

## Datuak

30 minuturo kontsultatzen dira, gasolindegi bakoitzeko eskaera batekin eta eremu eta erregai bakoitzeko beste batekin, denak batera. Gasolindegi askok egunean hainbat aldiz aldatzen dute prezioa, batez ere gauerdian eta goizean. Geoportalak huts egiten badu, azken prezioak 3 orduz gordetzen dira eta 5 minuturo saiatzen da berriro.

## Mugak

- Datuak Geoportal webguneko barne-zerbitzutik datoz; ez dago dokumentatuta eta abisatu gabe alda daiteke.
- Gasolindegi batzuek ulertzen ez diren ordutegiak argitaratzen dituzte, «L: 24H» adibidez; haien **Irekita** sentsorea ezezaguna geratzen da.
- Eremuek jendaurrean saltzen duten gasolindegiak bakarrik hartzen dituzte kontuan.

## Arazoak

- **Ezin da konektatu**: Geoportal webgunea batzuetan motel dabil edo erori egiten da. Azken prezioak 3 orduz gordetzen dira eta 5 minuturo saiatzen da berriro.
- **Gasolindegi bat ez da jada agertzen**: ixten bada edo prezioak argitaratzeari uzten badio, eguneraketa batzuen ondoren abisu bat agertzen da **Ezarpenak** > **Sistema** > **Konponketak** atalean, ezabatzeko.
- **Prezio-sentsore bat ez dago erabilgarri**: gasolindegiak erregai hori saltzeari utzi dio.

Beste zerbait? Ireki [arazo bat](https://github.com/jjprz/home-assistant-geoportal-gasolineras/issues).

## Desinstalatu

Ezabatu integrazioa **Ezarpenak** > **Gailuak eta zerbitzuak** ataletik. Gasolindegi edo eremu bakar bat kentzeko, erabili **Ezabatu** bere menuan.

## Kredituak

Datuak: Geoportal Gasolineras. Logotipoa Geoportal Gasolinerasena da. Integrazio hau ez dago Geoportal Gasolineras-ekin lotuta. Liburutegia: [aioprecioscarburantes](https://github.com/jjprz/aioprecioscarburantes).
