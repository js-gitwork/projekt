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

---

## 2026-12-03 – VPManhole: Selvstændige brøndrenoveringer

### Problem og fejlårsag

Brønd 200050S på projekt V167500 var markeret til
totalrenovering i C5, men fremgik ikke af VPManhole.

C5 tillader selvstændige brøndrenoveringer uden
installationsnummer (POSITIONTXT).

Manhole Bridge frasorterede tidligere alle registreringer
uden et gyldigt installationsnummer.

### Arkitekturbeslutning

Installation "0" reserveres som intern installationsreference
til selvstændige brøndrenoveringer i VPManhole.

- Der oprettes højst én installation 0 pr. projekt.
- Referencen oprettes automatisk efter behov.
- Både DS437 og Total understøttes.
- Et rigtigt markeret installationsnummer har prioritet.
- Installation 0 eksisterer kun lokalt i PostgreSQL.
- C5 forbliver autoritativ datakilde med læseadgang.
- Ingen databasemigrering nødvendig.
- Eksisterende billedmapper og afleveringer bevares.
- Nye billedmapper forventes navngivet:
  "<brøndnummer> Inst. 0".

Installation 0 er en teknisk reference og ikke en fysisk
produktionsinstallation.

### Ændrede komponenter

#### backend/c5_sync/manhole_bridge.py

- Understøtter tom POSITIONTXT, None og C5-markøren \x02.
- Tildeler installation "0" til selvstændige brønde.
- Genbruger eksisterende installationsreferencer.
- Genaktiverer om nødvendigt installation 0.
- Prioriterer rigtige markerede installationsnumre.
- Bevarer beskyttelsen af historisk afsluttede arbejder
  og allerede afleverede fotoopgaver.

#### backend/database/project_persistence.py

- Filtrerer installation 0 fra indkommende produktionsdata.
- Beskytter installation 0 mod deaktivering ved projektgemning.
- Bevarer en unik sequence for installationsreferencen.
- Opretter ikke produktionsopgaver for installation 0
  gennem synchronize_project().

#### backend/repositories/database_project_repository.py

- Filtrerer installation 0 fra almindelige projektdata.
- Forhindrer dermed referencen i at indgå i den normale
  produktionsplanlægning og holdtildeling.

#### backend/repositories/technical_asset_repository.py

- Filtrerer installation 0 fra den tekniske installationsliste.
- Bevarer selve brøndene i projektets tekniske oplysninger.
- Reserverer installation 0 mod almindelig manuel oprettelse.
- Beskyttelsen omfatter formaterne 0, 0.0 og 0,0.

#### tests/test_manhole_bridge.py

Ny regressionstestfil til C5-brøndsynkronisering.

### Verificerede resultater

- Ingen installation 0 fundet i eksisterende PostgreSQL-data
  eller i de undersøgte åbne C5-projekter før ændringen.
- Python-syntakskontrol bestået.
- Git diff --check bestået.
- 16 unittests bestået inklusive eksisterende VPManhole-tests.
- Forhåndsvisning på V167500 bestået.
- Forhåndsvisning på samtlige åbne projekter bestået.
- Ni tidligere oversete brøndrenoveringer importeret.
- Fire yderligere historisk afsluttede brønde identificeret
  uden oprettelse af nye fotoopgaver.
- 114 eksisterende registreringer uændrede ved første preview.

Importerede brønde:

| Projekt | Installation | Brønde | Type |
|---|---|---|---|
| V165980 | 0 | BR1B-BR8B | DS437 |
| V167500 | 0 | 200050S | Total |

VPManholeService.list_project_installations() returnerer
korrekt begge installationer med alle ni brønde.

Automatisk C5-synkronisering genaktiveret.

### Resterende integrationstests

- Praktisk billedregistrering på installation 0.
- ZIP-eksport og korrekt navngivning af billedmapper.
- Verificér at installation 0 forbliver aktiv efter en
  almindelig projektgemning i Rørbot.
- Verificér at installation 0 ikke vises i planlægningen.
- Eventuel reservation af øvrige numeriske nulformater.
- Kontrollér adfærd hvis C5 senere anvender nummer 0
  som et egentligt installationsnummer.

### Fortsættelsespunkt

Gennemfør resterende integrationstests ved næste relevante
praktiske brøndrenovering.

Ingen ændring af C5-data eller eksisterende billedhistorik.
