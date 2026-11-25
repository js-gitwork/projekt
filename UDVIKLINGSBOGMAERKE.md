# Rørbot – aktuelt udviklingsbogmærke 2026-11-25


## Udviklingsstatus – 25. november 2026

### Status

Den planbaserede undersøgelsesmotor og den native
Rørbot-agent fungerer nu sammenhængende i udviklingstest.

Dette er endnu ikke en produktionsintegration.

### Implementeret

- Selvstændig forståelse af informationsbehov.
- Generisk dataplanlægning og C5-kildeopdagelse.
- Statistisk profilering af kandidatfelter.
- Målrettet opslag i KnowledgeCatalog.
- Semantisk kandidatvurdering.
- Kritisk evidensgennemgang inden dataudtræk.
- Deterministisk optælling i Python.
- Deterministisk oversættelse af dokumenterede ENUM-koder.
- Bevarelse af historiske observationer og kildeproveniens.
- Selvstændigt værktøjsvalg i den native agent.
- Afklaringsværktøj ved væsentlig uafklaret usikkerhed.
- Uafhængig svargennemgang med faktiske undersøgelsesresultater.

Undersøgelsesværktøjet investigate_field_distribution
forbinder den native agent med den planbaserede motor.

### C5-adgang og datakilder

C5 er autoritativ datakilde.

SQL-kontoens rettigheder er kontrolleret:

- SELECT: tilladt.
- INSERT, UPDATE og DELETE: ikke tilladt.
- 318 synlige tabeller.

I udviklingsfasen ønskes generisk undersøgelsesadgang
til C5 frem for en fast AI-tabelliste.

Ikke alle eksisterende værktøjer er endnu frigjort
fra deres tidligere tabelbegrænsninger.

Inden produktionsintegration skal adgang styres
efter brugerlogin og aftalte roller.

Admin og direktion skal kunne have fuld adgang.
Øvrige rettigheder fastlægges med direktionen.

XALDICT er identificeret som kilde til strukturel
feltmetadata, herunder ENUM-datatyper.

Integration af XALDICT i den almindelige
undersøgelsesproces afventer.

De egentlige ENUM-betegnelser blev ikke fundet
tilgængelige gennem den undersøgte SQL-metadata.

### KnowledgeCatalog

Toms feltdokumentation er importeret og kontrolleret:

| Tabel | Dokumenterede felter |
|---|---:|
| ETPROKONPOST | 69 |
| ETPROKONTROL | 166 |
| PROJTABLE | 121 |
| Samlet | 356 |

Alle 356 feltbeskrivelser er genkendt som
betroet dokumentation.

70 dokumenterede ENUM-felter:
- 69 kodelister fortolket uden fejl.
- ETPROKONTROL.TILLADTYPE mangler kodeliste.

Syv feltnavne er normaliseret efter faktisk
XALDICT- og SQL-metadata.

To tidligere hypoteser er revideret med
dokumenteret feltmetadata.

Dokumenterede kodebetegnelser har forrang frem
for historiske observationer.

Kodebetydning er ikke automatisk en verificering
af feltets fulde forretningsbetydning.

Beskyttelsen af dokumenteret viden er bevaret.
Den native agents forsøg på at genregistrere
dokumenteret feltmetadata blev korrekt afvist.

### Gennemførte integrationstests

Testprojekt: V167310.

Spørgsmål:
Hvilke installationstyper findes på projektet,
og hvor mange registreringer findes der af hver type?

Rørbot fandt selv ETPROKONTROL.INSTEJER.

Testresultat:

| Kode | Dokumenteret betegnelse | Rækker |
|---:|---|---:|
| 4 | Punktrep. | 23 |
| 6 | Strømpeforing Filt | 13 |
| 12 | Udgår | 2 |
| | Samlet | 38 |

Alle observerede koder blev oversat ved hjælp
af betroet dokumentation.

Optællingen vedrører registreringer i den valgte
tabel, ikke nødvendigvis unikke eller udførte
installationer.

Projektdata er kun testresultater og må ikke
hardcodes som generel metodeviden.

### Effektivisering af native agent

Første autonome test:
- 19 runder.
- Omtrent 120 sekunder.
- Unødvendig brugerafklaring.
- Intet afsluttende brugbart svar.

Efter ændringer:
- 4 runder, heraf 3 værktøjskald.
- 27,73 sekunder.
- Korrekt svar med dokumenterede betegnelser.
- Uafhængig svargennemgang: complete=true.
- Ingen unødvendig brugerafklaring.
- Ingen unødvendige joins.

Resultatkontrollen modtager nu faktiske
undersøgelsesresultater, ikke kun kolonnenavne
og gennemførte tabelsammenkoblinger.

Dobbelt svargennemgang er fjernet.

Manglende joins udløser ikke længere automatisk
en advarsel.

### Næste udviklingstrin

Prioritet: Permanent læring og genbrug af
undersøgelsesmetoder samt reduktion af svartid.

Rørbot skal lære tre former for viden:

1. Feltviden.
2. Relationsviden.
3. Undersøgelses- og beregningsmetoder.

Feltviden og relationsviden er allerede etableret.
Systematisk genbrug af undersøgelsesmetoder
skal undersøges og færdiggøres.

Ønsket arbejdsgang:

- Identificér informationsbehovet.
- Find en tidligere anvendelig metode.
- Validér metodens forudsætninger.
- Hent aktuelle data fra C5.
- Beregn resultatet deterministisk.
- Anvend dokumenteret feltviden.
- Gennemfør proportional resultatkontrol.
- Ved utilstrækkelig metode: anvend den fulde
  undersøgelsesmotor.
- Gem ny generel metodeviden med evidens og
  passende verificeringsstatus.

Ingen projektspecifik hardcoding.
Ingen genbrug af forældede projektresultater.
Ingen permanent lagring af rå projektdata
som generel viden.

Før implementering skal eksisterende
KnowledgeCatalog-funktioner gennemgås,
så vi ikke opbygger parallelle komponenter.

Individuel tidsmåling af AI-kald, SQL-læsninger
og undersøgelsesværktøjer skal etableres.

Udviklingsmål for kendte simple metoder:
2-5 sekunder, hvis teknisk muligt.
Dette er endnu ikke en målt svartid.

### Fortsat udestående

- Genoptagelse af undersøgelser efter brugerafklaring.
- Automatisk opfølgning på væsentligt manglende evidens.
- Generisk read-only SQL-værktøj og dets sikkerhedstest.
- XALDICT-integration.
- Metodegenbrug.
- Deterministisk resultatkontrol.
- Produktionsintegration med eksisterende Rørbot-service.
- Bruger- og rollebaseret adgangskontrol.

Den eksisterende planlægger og scenariearkitektur
skal bevares.

Eksisterende domænelogik må ikke erstattes af
parallel AI-genereret forretningslogik.


---

# Tidligere udviklingsbogmærke

# Rørbot – udviklingsbogmærke 2026-10-29

STATUS
- C5-synkronisering fungerer: 1376 rækker, 0 ændringer ved gentagen kontrol.
- Ændringsjournal fungerer med schema_enrichment.
- Langhatlængde: ETPROKONPOST.RENOVLNG er implementeret.
- Hovedledning fakturering: NYLEDTVLXNGDE og NYLEDDIM er fundet, men endnu ikke importeret.
- Faktisk hovedledningslængde: ETPROKONINST.INSTALLNG er kandidat, ikke endeligt verificeret.

NÆSTE OPGAVE – KUN DENNE
Find SQL-kilden til Type i C5 projektoversigt.
Skeln sikkert mellem Strømpe Filt og Stramforing.
Brug V164470 Struer som sammenligningsprojekt.
Gæt ikke ud fra INSTEJER, FILTINST eller INSTTYPE.

EFTERFØLGENDE
1. Udvid reader.py med verificerede faktureringsfelter.
2. Test preview, apply og journal.
3. Byg produktionsrapport pr. dato, dimension og foringstype.

SIKKERHEDSNÅLE
- Manglende faktisk installationslængde på hovedledning/langhat.
- Backendfejl på relining-forespørgsel for V166620 og V166660.
- Periodisk C5-synkronisering.
- Administrativ projektlukning.
- Månedlig afregningsrapport 15.-14.
