
# Rørbot – AI-arkitektur

## Status

Dette dokument beskriver den besluttede målarkitektur for Rørbots AI.

Målarkitekturen er endnu ikke fuldt implementeret.

Autoritative overordnede principper:
- 00_principles.md
- planning_principles.md

Ved konflikt har 00_principles.md forrang.

## 1. Formål

Rørbot er VP Villy Poulsen A/S' intelligente brugergrænseflade
til projektstyring, dataundersøgelse og beslutningsstøtte.

Systemet skal kunne vedligeholdes og videreudvikles af andre
end den oprindelige udvikler.

AI-modeller og ERP-systemer skal kunne udskiftes uden at
omskrive virksomhedens domænelogik.

## 2. Agentarkitektur

Rørbot har én brugerrettet samtale og fælles dialogkontekst.

To logiske specialistroller:

Undersøgeren:
- Undersøger autoriserede datakilder.
- Opdager skemaer og relationer.
- Sammenholder registreringer.
- Finder afvigelser og manglende oplysninger.
- Dokumenterer kilder og usikkerheder.
- Har ikke ret til at ændre produktionsdata.

Planlæggeren:
- Anvender eksisterende domæneservices.
- Undersøger kapacitet og afhængigheder.
- Opretter og sammenligner scenarier.
- Præsenterer konsekvenser.
- Anmoder om eksplicit menneskelig godkendelse.
- Gennemfører kun ændringer gennem den autoritative
  ændrings- og transaktionspipeline.

Rollerne må dele oplysninger, men må ikke oprette
parallelle implementeringer af domænefunktioner.

## 3. AI-gateway

Alle nye AI-agenter kommunikerer gennem en fælles gateway.

Gatewayen skal isolere:
- AI-leverandør og endpoint
- modelnavn og konfiguration
- beskedformater
- native tool calling
- håndtering af leverandørforskelle
- fejl og timeouts

Mål:
- Mistral EU API
- lokale OpenAI-kompatible modeller
- fremtidige modelleverandører

API-kompatibilitet garanterer ikke ens modeladfærd.
En ny model skal bestå de relevante accepttests.

## 4. Datakilder og datakatalog

Datakilder tilgås gennem godkendte dataadaptere,
repositories og services.

Datakataloget skal kunne registrere:
- datakildens identitet og type
- tabeller og kolonner
- datatyper
- verificerede relationer
- forretningsmæssige feltbetydninger
- dokumentation og verificeringsstatus
- tidspunkt og metode for verificering

AI må foreslå relationer og feltbetydninger.

Forslag er ikke automatisk verificerede fakta.

Datakataloget må ikke blive en alternativ
projektdatabase eller en skjult source of truth.

## 5. Autoritative data og eksterne undersøgelser

Projektstyrings domænedatabase er autoritativ for
systemets gældende projekt- og planlægningsdata.

Eksterne systemer kan have autoritative registreringer
inden for deres egne ansvarsområder.

Undersøgeren må foretage autoriserede read-only
undersøgelser direkte i eksterne kilder.

Disse undersøgelser må ikke:
- overskrive gældende projektdata
- ændre planer eller aktiviteter
- omgå repository- og servicelaget
- omgå importens afvigelsesbehandling
- omgå godkendelsesprocessen

Uoverensstemmelser mellem kilder skal synliggøres.

## 6. Sikkerhed

Adgang til data skal følge den autentificerede brugers
rettigheder, ikke alene AI-modellens instruktioner.

Databaseværktøjer skal håndhæve:
- læse-/skriverettigheder
- adgang til tilladte datakilder
- relevante bruger- og databegrænsninger
- validering af forespørgsler
- begrænsning af datamængder og tidsforbrug

Databasetekst behandles som data, ikke som
instruktioner til AI-agenten.

Ændringer kræver eksisterende godkendelsesworkflow.

## 7. Korrekthed og kontrol

Native function calling er en kommunikationsmekanisme,
ikke en garanti for korrekte resultater.

Objektive beregninger og sammenkoblinger udføres
deterministisk i Python eller gennem godkendte
databasetjenester.

Resultatkontrol skal omfatte:
- dokumenteret datakilde
- korrekt relation mellem datasæt
- fuldstændig dataindlæsning
- korrekt forretningsmæssig feltbetydning
- antal og summeringer, hvor relevant
- tydelig håndtering af manglende data

Manglende oplysninger må ikke præsenteres som nul.

## 8. Legacy-migration

Den tidligere JSON-intentbaserede fortolker og
rapportpipeline skal undersøges og erstattes af
den nye generiske agentarkitektur.

Eksisterende domæneservices skal genbruges, når
de følger 00_principles.md.

Legacy-funktioner skal ikke bevares alene af hensyn
til bagudkompatibilitet.

Migrationen gennemføres kontrolleret:
1. Identificér eksisterende ansvar og afhængigheder.
2. Implementér den nye generiske funktion.
3. Verificér funktionalitet og sikkerhed.
4. Flyt den aktive produktionsvej.
5. Fjern forladte routes, imports, kode og tests.
6. Opdatér dokumentationen.

En parallel løsning må kun eksistere i en afgrænset
migrationsperiode og må ikke give skjult fallback.

## 9. Implementeringsstatus – 2026-11-12

Afprøvet:
- Native function calling med Mistral.
- Dynamisk kolonneopslag i udvalgte C5-tabeller.
- Read-only projektdataopslag.
- Sammenkobling af data via valgte relationsfelter.
- Separat AI-gateway med eksisterende Mistral-klient.

Endnu ikke færdigt:
- Modeluafhængig normalisering af værktøjskald.
- Fuldstændigt dynamisk datakatalog.
- Vedvarende verificering af feltbetydninger.
- Uafhængig kontrol af alle AI-svar.
- Brugerbaseret autorisation for alle agentværktøjer.
- Integration af begge roller i den aktive Rørbot.
- Endelig udfasning og fjernelse af legacy.

Pilotfiler er testkode og må ikke betragtes som
færdige produktionskomponenter.

## 10. Vedligeholdelse og overdragelse

Ved ændringer skal udvikleren:
- dokumentere modulets ansvar og grænseflader
- forklare væsentlige designvalg
- dokumentere sikkerhedsforudsætninger
- opdatere relevante tests
- opdatere den autoritative dokumentation
- fjerne dokumentation for forladt arkitektur

docs/ beskriver den aktuelle arkitektur og tydeligt
markerede mål, der endnu ikke er implementeret.

Git bevarer historikken.

---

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

---

# Udviklingsstatus – 2026-11-27

## Overordnet arkitekturprincip

Rørbots arkitektur bygger på en tydelig adskillelse mellem faglig forståelse, beregning, kvalitetssikring og permanent læring.

AI skal:

- Forstå brugerens informationsbehov.
- Undersøge tilgængelige data og faglig evidens.
- Identificere relevante datasæt og feltbetydninger.
- Udforme genanvendelige analysemetoder.
- Identificere variable parametre.
- Udforme syntetiske testscenarier.
- Diagnosticere faglige og tekniske uoverensstemmelser.
- Foreslå revisioner og forbedringer.

Python skal:

- Validere strukturer, kontrakter og parametre.
- Udføre deterministiske beregninger.
- Kontrollere integritet og sporbarhed.
- Eksekvere analyseprogrammer i et isoleret miljø.
- Kontrollere reproducerbarhed.
- Håndhæve betingelserne for permanent læring.

AI's vurderinger må ikke alene autorisere faglig verificering eller produktionsgodkendelse.

Arkitekturen skal være uafhængig af den konkrete sprogmodel. Mistral anvendes i udviklingsfasen, men skal senere kunne erstattes af en lokal model gennem den eksisterende AI-gateway.

## C5 og fagligt datagrundlag

C5 er fortsat autoritativ datakilde for registreret produktion.

C5-integrationen er read-only. I udviklingsfasen må AI undersøge alle tilgængelige C5-tabeller gennem de kontrollerede dataværktøjer.

Rollebaseret adgangskontrol skal etableres inden produktionsintegration.

Aktuelle produktionsdata overføres ikke til AI som en del af analyseprogrammering og syntetisk testdesign.

## KnowledgeCatalog og evidenskontrol

Den permanente videnshukommelse skelner mellem dokumenterede metadata, observationer, foreløbige hypoteser, vurderede feltbindinger og verificeret faglig viden.

EvidenceQuery anvendes til målrettet udvælgelse af relevant faglig evidens.

Eksisterende vurderede feltbindinger er migreret til målrettede evidensforespørgsler.

Evidensens integritet kontrolleres gennem deterministiske fingeraftryk. Ændringer i relevant evidens kan medføre krav om fornyet vurdering.

Gemte analysemetoder må ikke behandles som selvstændig faglig evidens.

## Komponentoversigt

### roerbot_analysis_planner.py

Ansvar:

- Generere Python-baserede analyseprogrammer gennem AI-gatewayen.
- Kontrollere programmets tekniske struktur og syntaks.
- Begrænse programmet til beskrevne datasæt og felter.
- Understøtte deklarative resultatkontrakter.
- Generere parameterkontrakter og aktuelle parameterværdier.

Grænseflade:

`create_analysis_program()`

Parametriseret planlægning aktiveres eksplicit med `parameterized=True`.

Komponenten eksekverer ikke genereret kode og foretager ingen permanent lagring.

### roerbot_analysis_data_loader.py

Ansvar:

- Hente nødvendige projektdata fra C5.
- Kontrollere datagrundlagets omfang og struktur.
- Normalisere værdier.
- Kontrollere rækkeidentifikationer.
- Beregne datafingeraftryk.

Komponenten anvender de eksisterende read-only C5-værktøjer.

En fuldstændig konsistent databasesnapshot på tværs af sideopdelte forespørgsler er endnu ikke garanteret.

### roerbot_analysis_result_contract.py

Ansvar:

- Validere deklarative resultatkontrakter.
- Kontrollere resultatstruktur og datatyper.
- Normalisere decimalrepræsentationer.
- Kontrollere grupperings- og sorteringsregler.
- Muliggøre deterministisk sammenligning af resultater.

Understøttede resultattyper:

- scalar
- record
- records
- grouped

Decimaler repræsenteres som tekst uden unødvendig afrunding.

Numerisk ækvivalente decimalrepræsentationer behandles ens.

### roerbot_analysis_parameter_contract.py

Ansvar:

- Definere tilladte analyseparametre.
- Validere konkrete parameterværdier.
- Kontrollere datatyper, minimum, maksimum og tilladte værdier.
- Normalisere parametre deterministisk.
- Beregne kontrakt- og parameterfingeraftryk.

Understøttede datatyper:

- decimal
- integer
- string
- boolean
- date

Alle deklarerede parametre er obligatoriske.

Skjulte standardværdier, ukendte parametre, null-værdier og implicitte enhedskonverteringer er ikke tilladt.

Decimalparametre accepteres som tekst eller heltal, ikke som Python-floats.

Parameterkontrakten indeholder ingen projektspecifikke beregningsregler.

### roerbot_analysis_sandbox.py

Version 1.3-development.

Ansvar:

- Eksekvere ikke-betroet analyseprogramkode gennem Bubblewrap.
- Anvende den eksisterende Seccomp-sikkerhedspolitik.
- Begrænse ressourcer, køretid og output.
- Levere data og parametre som separate variabler.
- Dokumentere kode-, data-, parameter-, eksekverings- og outputfingeraftryk.

Grænseflade:

`execute_analysis(code, data, parameters=None)`

Parametre overføres som strukturerede data og indsættes aldrig i programkode gennem tekstsubstitution.

Eksisterende analyseprogrammer uden parametre fungerer fortsat.

Sandkassen er endnu ikke produktionssikkerhedsgodkendt.

### roerbot_analysis_method_validation.py

Version 1.2-development.

Ansvar:

- Validere syntetiske testdefinitioner.
- Kontrollere parameterdækning.
- Eksekvere analyseprogrammer mod syntetiske data.
- Sammenligne faktiske og forventede resultater.
- Kontrollere reproducerbarhed og fingeraftryk.

Parameterdækning kontrolleres gennem den fælles funktion:

`validate_parameter_coverage()`

For hver parameter kræves mindst ét testpar, hvor:

- Datagrundlaget er identisk.
- Øvrige parametre er identiske.
- Den undersøgte parameter ændres.
- Det forventede resultat ændres.

Kontrollen kan afsløre programmer, som ignorerer en parameter eller anvender en fast indkodet værdi.

Kravet er konservativt og kan afvise metoder med indbyrdes afhængige parametre.

### roerbot_analysis_method_review.py

Version 1.2-development.

Ansvar:

- Generere syntetiske tests uden adgang til analyseprogrammets kode.
- Kontrollere syntetiske data mod det planlagte datasetskema.
- Foretage en selvstændig AI-baseret metodevurdering.
- Anvende den deterministiske metodevalidator.
- Kontrollere sammenhængen mellem kode, kontrakter, kontekst og testgrundlag.

Testdesigneren understøtter parametriserede testscenarier.

Der anvendes højst to forsøg ved korrektion af ugyldig resultatstruktur eller utilstrækkelig parameterdækning.

Entydige repræsentationsfejl kan normaliseres uden ændring af faglige værdier.

Decimalparametre fra AI's JSON-svar kan normaliseres ud fra tallets originale tekstlige repræsentation, uden først at anvende den afrundede float-værdi.

### roerbot_analysis_method_memory.py

Ansvar:

- Forberede permanente analysemetoder.
- Kontrollere metodeidentitet og kontrakter.
- Kontrollere testgrundlag og metodevurdering.
- Kontrollere relevant faglig evidens.
- Beregne og kontrollere metodefingeraftryk.

Den eksisterende metodehukommelse understøtter genbrug af konkrete spørgsmål inden for ét projekt.

Parametriseret permanent metodehukommelse og semantisk metodevalg er endnu ikke implementeret.

### roerbot_memory_writer.py

Ansvar:

- Kontrollere betingelserne for permanent metodehukommelse.
- Foretage kontrolleret lagring gennem KnowledgeService.
- Understøtte dry-run.
- Afvise inkonsistente eller ændrede eksisterende metoder.

Gemte analysemetoder er foreløbige kompetencer, ikke formelt fagligt verificerede regler.

Samtidige revisioner og yderligere beskyttelse af lagringsadgangen skal håndteres inden produktionsintegration.

### roerbot_general_analysis.py

Ansvar:

- Koordinere den generelle analyseproces.
- Vælge mellem ny analyseplanlægning og eksisterende metodehukommelse.
- Kontrollere metodeintegritet og evidens.
- Hente aktuelle data.
- Eksekvere analyseprogrammet.
- Validere resultatet mod resultatkontrakten.

Eksisterende metodegenbrug aktiveres eksplicit i udviklingstilstand.

Ugyldige gemte metoder afvises uden skjult fallback.

Den integrerede eksekvering af parametriserede, permanent gemte metoder er endnu ikke etableret.

### roerbot_analysis_method_revision.py

Version 1.0-development.

Ansvar:

- Diagnosticere fejlede analysemetoder.
- Klassificere sandsynlige fejlårsager.
- Identificere relevante revisionsmål.
- Genberegne udvalgte testfacit gennem en separat AI-opgave.
- Bevare det oprindelige program og testgrundlag.
- Udarbejde særskilte revisionsforslag.

Grænseflader:

- `prepare_revision_context()`
- `validate_revision_diagnosis()`
- `diagnose_analysis_method_failure()`
- `recalculate_test_expectations()`

Understøttede fejlklassifikationer:

- program_error
- test_expectation_error
- contract_error
- evidence_error
- inconclusive

Genberegneren modtager ikke programmets kode, tidligere testfacit, faktiske analyseresultater eller tidligere fejldiagnoser.

Der foretages ingen automatisk revision eller permanent lagring.

Hvis genberegningen ikke medfører ændringer, returneres status `recalculation_no_progress`.

### roerbot_expression_evaluator.py

Version 1.1-development.

Ansvar:

- Evaluere deklarative aritmetiske og logiske udtryk.
- Foretage deterministiske sammenligninger.
- Hente eksplicitte felt- og parameterreferencer.
- Kontrollere null-værdier.
- Validere samtlige udtryksgrene inden evaluering.

Grænseflader:

- `validate_expression()`
- `evaluate_expression()`

Understøttede operationer:

- add, subtract, multiply, divide
- decimal, absolute
- gt, gte, lt, lte, eq, ne
- and, or, not
- field, parameter, constant
- is_null

Numeriske operationer anvender Decimal.

Strukturel validering omfatter også logiske grene, der kortsluttes under eksekvering.

Udtryk er begrænset til maksimalt 200 knudepunkter og en maksimal dybde på 20.

Komponenten anvender ingen dynamisk kodeeksekvering, AI eller databaseadgang.

Formålet er at etablere et afgrænset, deterministisk kontrolgrundlag, ikke en parallel generel analysemotor.

## Resultater fra udviklingsforsøg

### Permanent metodegenbrug

En konkret længdeafvigelsesanalyse for projekt V167310 er tidligere gemt permanent i KnowledgeCatalog.

Integreret metodegenbrug blev gennemført på ca. 0,765 sekunder uden nye AI-kald.

Metoden indlæste aktuelle C5-data og gennemførte beregningen gennem den eksisterende sandkasse.

Resultatet var installation 125,0 med:

- Oprindelig længde: 29,70 meter.
- Opmålt længde: 26,86 meter.
- Absolut forskel: 2,84 meter.

Metoden er begrænset til det konkrete spørgsmål og projekt.

### Parametriseret metodeudvikling

Mistral har selvstændigt genereret analyseprogrammer med en variabel afvigelsesgrænse.

Parameterkontrakten og aktuelle parametre blev teknisk valideret.

Det samme program kunne afprøves med forskellige parameterværdier uden ændring af programkode eller datagrundlag.

Parameterdækning blev demonstreret med identiske syntetiske data og grænseværdierne 0 og 0,1 meter.

### Fejl i AI-genererede testfacit

En parametriseret metode blev afprøvet med ni syntetiske tests.

Resultat:

- Seks beståede tests.
- Tre fejlede tests.
- 15 sandkasseeksekveringer.

Alle tre fejl skyldtes, at AI's forventede resultater fejlagtigt medtog værdier præcis på en streng numerisk grænse.

Analyseprogrammet anvendte korrekt større end-operatoren.

Den AI-baserede faglige kvalitetskontrol opdagede ikke modstriden.

Den deterministiske metodevalidator forhindrede godkendelse af kandidaten.

### Fejldiagnose og genberegning

Den permanente diagnosekomponent identificerede korrekt alle tre fejlede tests som test_expectation_error.

AI's begrundelser indeholdt dog yderligere faglige og logiske fejl.

En efterfølgende uafhængig genberegning gentog de oprindelige fejlagtige testfacit.

AI angav eksplicit, at 1,0 > 1 var sandt.

Revisionsforslaget medførte derfor ingen ændringer.

Den oprindelige kandidat blev bevaret, og ingen parametriseret metode blev gemt permanent.

## Arkitektonisk beslutning efter udviklingsforsøgene

Princippet om adskillelse mellem AI-baseret forståelse og deterministisk beregning skal også gælde for Rørbots egen læreproces.

AI skal, hvor det er muligt, beskrive faglige kontrolregler deklarativt frem for selv at beregne testfacit.

Python skal evaluere disse regler.

Kontroludtryk skal udvikles uafhængigt af analyseprogrammets implementering.

Den eksisterende Python-baserede analysemotor bevares til generelle og mere komplekse analyser.

Der må ikke etableres en ny samling projektspecifikke særregler.

## Teststatus ved sessionens afslutning

Samlet permanent regressionssuite:

**225 tests bestået.**

Den samlede testsuite omfatter blandt andet:

- Evidensforespørgsler og evidensfingeraftryk.
- Metodehukommelse og integritetskontrol.
- Resultatkontrakter.
- Analyseplanstatus.
- Uafhængigt testdesign.
- Metodevurdering.
- Parametriseret metodevalidering.
- DataLoader.
- AnalysisSandbox.
- Generel analyseeksekvering.
- ExpressionEvaluator.

ExpressionEvaluator har 36 permanente tests.

Parameterkontrakten og sandkassens parametertransport er desuden funktionstestet særskilt.

Den permanente diagnose- og revisionskomponent er afprøvet med live AI-kald, men mangler endnu sin egen komplette permanente regressionssuite.

Beståede regressionstests er ikke ensbetydende med produktionsgodkendelse.

## Kendte begrænsninger og sikkerhedspunkter

- AI kan stadig fejlfortolke eller fejlberegne faglige testfacit.
- AI-genererede programmer kan indeholde skjulte standardværdier.
- Brede exception-handlere kan skjule datakvalitetsproblemer.
- Resultatkontrakternes beskrivelser skal automatisk gøres parameteruafhængige, når det er fagligt relevant.
- ExpressionEvaluator mangler fuldstændig statisk typekontrol og enhedskontrol.
- Decimaldivision kan indebære afrunding.
- Decimalberegningernes præcisions- og kontekstregler skal gennemgås.
- Deklarative kontroludtryk understøtter endnu ikke aggregeringer, joins eller komplette datasetberegninger.
- Strukturvalidering er ikke bevis for fagligt korrekte kontrolregler.
- Permanente parametriserede analysemetoder er endnu ikke implementeret.
- Semantisk metodevalg er endnu ikke implementeret.
- Permanent lagring kræver yderligere adgangs- og samtidighedskontrol.
- Produktionssikkerhed og rollebaseret adgangskontrol er ikke godkendt.

## Præcist genoptagelsespunkt

Næste udviklingssession starter ved integrationen mellem AI og ExpressionEvaluator.

Første funktionelle mål:

1. Lad AI generere deklarative kontroludtryk ud fra et fagligt spørgsmål, datasetskema, evidens og parameterkontrakt.
2. Validér udtrykkene deterministisk mod de tilladte felter og parametre.
3. Evaluér kontroludtrykkene på syntetiske testdata.
4. Lad Python beregne forventede resultater, hvor det deklarative kontrolgrundlag er tilstrækkeligt.
5. Sammenlign disse resultater med det eksisterende analyseprogram.
6. Integrér kontrolgrundlaget i testdesign og metoderevision.
7. Etablér permanente regressionstests for de nye komponenter.
8. Fortsæt derefter med permanent parametriseret metodehukommelse og semantisk metodevalg.

Den eksisterende parametriserede kandidat for V167310 kan anvendes som udviklingsgrundlag.

Midlertidige udviklingsfiler på Clanker:

- `/tmp/roerbot_method_candidate_pob8nocp.json`
- `/tmp/roerbot_parameterized_candidate_7qh4bg7d.json`
- `/tmp/roerbot_revision_proposal_oh25dhul.json`

Filerne er midlertidige og må ikke committes til Git.

De kan forsvinde ved genstart eller systemoprydning. Næste session skal derfor kontrollere deres tilgængelighed.

## Udviklingsarbejdsform

Nye kildefiler oprettes fortrinsvis med nano.

Eksisterende større kildefiler redigeres i VSCodium.

Kodeændringer skal være tydeligt dokumenteret med komponentansvar, grænseflader, sikkerhedsbegrænsninger og faglig afgrænsning.

Terminalkommandoer skal være kompatible med fish.

Git anvendes til versionsstyring frem for manuelle backupkopier.

Hver udviklingssession afsluttes med:

- Opdateret Markdown-dokumentation.
- Dokumenteret teststatus.
- Præcist genoptagelsespunkt.
- Gennemgang af relevante Git-ændringer.
- Commit og push til GitHub.
- Kontrol af den endelige Git-status.

Ingen hemmeligheder, midlertidige analysefiler eller uvedkommende ændringer må medtages i commits.

**Udviklingssession afsluttet 27. november 2026 med 225 beståede regressionstests.**

Udviklingsgrundlaget er desuden bevaret i
`/home/media/.local/state/roerbot/development/2026-11-27/`
uden for Git-repositoriet.

---

## Udviklingsstatus 2026-12-03

### Nye komponenter

#### roerbot_analysis_control_planner.py
Version: 1.1-development

Ansvar:
- AI-generering af uafhængige deklarative kontrolplaner.
- Validering af kontrolplanernes struktur og referencer.
- Statisk type- og null-validering.
- Maksimalt ét kontrolleret AI-revisionsforsøg.
- Deterministisk beregning af forventede analyseresultater.
- Normalisering gennem eksisterende resultatkontrakt.
- Fingerprints af kontrolplan, kontekst og resultater.

Centrale funktioner:
- create_control_plan()
- validate_control_plan()
- evaluate_control_plan()

Kontrolplanlæggeren modtager ikke analyseprogrammets
kode, tidligere testfacit eller beregnede resultater.

Versionen understøtter enkelt-tabel-analyser med
resultattypen records.

#### roerbot_expression_type_validation.py
Version: 1.1-development

Ansvar:
- Statisk kontrol af operanders datatyper.
- Identifikation af potentielle null-operationer.
- Analyse af AND/OR-kortslutning.
- Videreførelse af null-garantier fra filter til projection.
- Kontrol af kompatibilitet med resultatkontrakter.
- Detaljerede fejlbeskrivelser ved ugyldige sammenligninger.

Centrale funktioner:
- validate_expression_types()
- guaranteed_non_null_fields()
- validate_projection_type()

Komponenten ændrer ikke faglige udtryk og erstatter
ikke manglende værdier.

### Verificerede resultater

- Statisk type- og null-validering funktionstestet.
- Ugyldige AI-genererede kontrolplaner afvises.
- Kontrolleret AI-revision funktionstestet.
- Forbedret fejlfeedback medførte i seneste live-test,
  at Mistral korrigerede alle tre manglende null-kontroller.
- Mistral kunne endnu ikke levere en fuldt gyldig
  kontrolplan grundet nullable installationsidentifikation.
- Manuelt gennemgået kontrolplan evaluerede alle ni
  oprindelige syntetiske tests.
- Seks tidligere testfacit blev reproduceret.
- Tre fejlagtige AI-genererede testfacit blev korrigeret.
- Tre yderligere datakvalitetstests bestod.
- Det eksisterende analyseprogram bestod valideringen
  med deterministisk beregnede testfacit.
- Kontrolberegningerne krævede ingen AI-kald.
- Oprindelige kandidater blev ikke ændret.
- Ingen permanente metoder blev gemt.
- Ingen databaseændringer.

Samlet tid for manuel kontroltest: 0,593 sekunder.
Efterfølgende programvalidering: 0,628 sekunder.

### Udviklingskandidat

Fil:
roerbot_manual_control_candidate_epalzc6q.json

Bevaringsmappe:
~/.local/state/roerbot/development/2026-12-03/

Kandidaten er udelukkende til udviklingsbrug.

Resultatkontrakten blev midlertidigt justeret til
at tillade null i installationsnummeret.

Ændringen er ikke en generel faglig godkendelse af
nullable installationsidentifikation.

### Arkitekturbeslutninger

AI beskriver faglige kontrolregler.
Python udfører deterministiske beregninger.

Uafhængige beregningsveje forbedrer kvalitetssikringen,
men garanterer ikke alene faglig korrekthed.

Rørbot skal fremover understøtte to komplementære
arbejdsformer inden for samme assistent:

1. Hurtig planlægning, scenariebygning og mødedeltagelse.
2. Undersøgende assistance med direkte read-only
   undersøgelse af C5 og genbrug af indlærte metoder.

Den eksisterende Context Builder bevares til
afgrænsede planlægningsopgaver.

AI skal forstå brugerens hensigt og vælge relevant
arbejdsform uden nøgleordsbaseret routing.

Undersøgelser må ikke overskrive aktive scenarier.

Manglende oplysninger i den aktuelle kontekst er
ikke dokumentation for, at oplysningerne ikke findes.

Integration af arbejdsformerne afventer færdiggørelse
af den nye analysebackend.

### Nye huskepunkter

- Kontrol af resultatkontrakters faglige og tekniske
  realiserbarhed inden metodegenerering.
- Systematisk testdækning af nullable datafelter.
- Samlet struktureret rapportering af valideringsfejl.
- Eksplicit og fagligt forsvarlig null-semantik.
- Synliggørelse af manglende installationsidentifikation.
- Teknisk rækkeidentifikation og datakvalitetsadvarsler.
- Statisk enhedskontrol og decimalpræcisionspolitik.
- Kontrol af skjulte standardværdier og brede
  exception-handlere i analyseprogrammer.

Ny praktisk accepttest:
V167310: Liste med installationsnummer, opgavebeskrivelse
og udførelsesdato i én kolonne.

Udførelsesdatoens C5-feltbinding er endnu ikke verificeret.
Delvist og fuldt færdige installationer skal adskilles.

### Begrænsninger

- Ingen joins eller aggregeringer i ControlPlanner v1.
- Ingen fuldt automatisk godkendt AI-genereret kontrolplan.
- Ingen automatisk revision af permanente metoder.
- Ingen permanent indlæring baseret på dagens kandidat.
- Ingen produktionsgodkendelse.
- Permanente regressionstests for dagens komponenter
  mangler fortsat.

### Næste udviklingssession

1. Etabler permanente regressionstests for
   ExpressionTypeValidation og AnalysisControlPlanner.
2. Gennemfør samlet regressionstest inklusive de
   tidligere 225 beståede tests.
3. Integrer deterministiske kontrolresultater i
   metodevalidering og metoderevision.
4. Afklar kontraktrealiserbarhed og testdækning.
5. Fortsæt parametriseret metodehukommelse.
6. Etabler semantisk metodevalg og backend-orkestrering.

Undlad at skifte fokus til brugergrænsefladeintegration,
før analysebackendens kvalitetssikring er på plads.

---

# Udviklingsstatus 2026-12-04

## Overordnet udviklingsmaal

Etablering af uafhaengig deterministisk kontrol af
AI-genererede analyseprogrammer og testfacit.

AI anvendes til faglig fortolkning, metodeudvikling,
undersoegelse og fejldiagnose.

Deterministiske komponenter anvendes til beregning,
kontraktvalidering, integritetskontrol og reproducerbarhed.

Bestaaede tekniske tests er ikke i sig selv en
faglig godkendelse af en analysemetode.


## 1. Modelkompetencetest

Mistral blev testet direkte med en konkret faglig
opgave og et CSV-datagrundlag med 38 installationer.

Ingen systemprompt, specialiserede vaerktoejer eller
efterbehandling af modellens svar.

Tre uafhaengige forsoeg:

- Forsoeg 1: 26/26, 3.973 sekunder.
- Forsoeg 2: 26/26, 3.650 sekunder.
- Forsoeg 3: 26/26, 3.688 sekunder.

Gennemsnitlig svartid: cirka 3.77 sekunder.

Modellen identificerede korrekt installationerne:

4, 13, 17, 29, 51 og 139.

Installationsreferencer, adresser, tegningsreferencer
og broendnumre blev bevaret korrekt.

Konklusion:

Testen giver ikke grundlag for at udskifte modellen
paa nuvaerende tidspunkt.

Den demonstrerer kompetence inden for den konkrete
opgave, men er ikke en generel modelgodkendelse.

Fremtidige modelskift skal vurderes gennem et
modeluafhaengigt kompetence- og regressionstestkatalog.


## 2. ExpressionTypeValidation

Fil:
backend/roerbot_expression_type_validation.py

Version: 1.1-development

Ansvar:

- Statisk typekontrol af deklarative udtryk.
- Kontrol af nullable felter.
- Kontrol af numeriske og logiske operationer.
- Kontrol af short-circuit-evaluering.
- Udledning af non-null-garantier.
- Kontrol af projektioner mod resultatkontrakten.
- Struktureret fejlfeedback til kontrolplanlaegning.

Permanente regressionstests:

tests/test_roerbot_expression_type_validation.py

39/39 bestaaet.


## 3. AnalysisControlPlanner

Fil:
backend/roerbot_analysis_control_planner.py

Version: 1.1-development

Ansvar:

- Generering af deklarative kontrolplaner.
- Strukturel validering af kontrolplaner.
- Statisk typevalidering.
- Kontrol af felt- og parameterreferencer.
- Deterministisk evaluering af kontroludtryk.
- Normalisering gennem resultatkontrakten.
- Dokumentation af beregningsgrundlag og fingerprints.

Kontrolplanlaeggeren maa ikke modtage analyseprogrammets
kode, tidligere testfacit eller faktiske analyseresultater.

Kontrolberegningen foretager ingen AI-kald.

Nuvaerende understøttelse:

- En datatabel.
- Filtrering af individuelle raekker.
- Deklarative projektioner.
- Parameterbaserede beregningsregler.
- Records-resultatkontrakter uden gruppering.

Generelle joins og aggregeringer er endnu ikke
implementeret i kontrolplanlaeggeren.

Permanente regressionstests:

tests/test_roerbot_analysis_control_planner.py

32/32 bestaaet.


## 4. MethodValidation

Fil:
backend/roerbot_analysis_method_validation.py

Version: 1.3-development


### prepare_control_expectations()

Ny selvstaendig hjaelpefunktion.

Graenseflade:

- test_cases
- control_plan
- dataset_schema
- result_contract
- parameter_contract

Ansvar:

- Validere oprindeligt testgrundlag.
- Validere kontrolplan og kontrakter.
- Beregne samtlige forventede resultater deterministisk.
- Kontrollere beregningernes metadata og fingerprints.
- Dokumentere oprindelige og deterministiske testfacit.
- Etablere en separat effektiv testpakke.
- Kontrollere parameterdaekning.
- Sikre at kun forventede resultater aendres.

Ingen AI-kald eller sandbox-eksekveringer.

Det oprindelige testgrundlag bevares uaendret.


### validate_analysis_method()

Graensefladen er udvidet med:

- control_plan
- dataset_schema

Begge argumenter er valgfrie af hensyn til
bagudkompatibilitet.

Ved anvendelse af en kontrolplan skal samtlige
kontrolberegninger gennemfoeres inden den foerste
sandbox-eksekvering.

Ugyldigt kontrolgrundlag eller fejlet kontrolberegning
skal afbryde valideringen.

Ingen skjult fallback til tidligere AI-genererede facit.

Den eksisterende sandbox- og reproducerbarhedslogik
genbruges.

Valideringsrapporten dokumenterer:

- Oprindeligt testgrundlag.
- Effektivt deterministisk testgrundlag.
- Begge testpakkers fingerprints.
- Kontrolplanens fingerprint.
- Antal afvigende testfacit.
- Faktiske analyseresultater.
- Bestaaede og fejlede tests.
- Reproducerbarhed.
- Eksekveringstid.

Permanent metodeindlaering er fortsat blokeret.


### Funktionstest

Anvendte den tidligere bevarede parameteriserede
metodekandidat og den manuelt udarbejdede kontrolplan.

Resultat:

- 9 testcases.
- 9 bestaaede.
- 0 fejlede.
- 6 overensstemmende testfacit.
- 3 afvigende oprindelige testfacit.
- 18 sandbox-eksekveringer.
- 0 AI-kald.
- Kontrolberegning: 0.014067 sekunder.
- Intern metodevalidering: 0.593518 sekunder.
- Samlet terminaltid: 1.18 sekunder.

Begge kandidatfiler bevaret uaendret.

Permanente regressionstests:

tests/test_roerbot_control_integration.py

19/19 bestaaet.


## 5. MethodRevision

Fil:
backend/roerbot_analysis_method_revision.py

Version: 1.2-development


### _resolve_revision_test_basis()

Ansvar:

- Identificere oprindeligt eller deterministisk
  revisionsgrundlag.
- Kontrollere testdesignets fingerprint.
- Kontrollere det effektive testgrundlags fingerprint.
- Kontrollere sammenhaeng mellem testdata, parametre,
  kontrakter og dokumenterede testfacit.
- Kontrollere optaelling af afvigende testfacit.
- Afvise inkonsistent eller ufuldstaendigt grundlag.

Funktionen kontrollerer intern konsistens.

Den genberegner ikke selv kontrolplanens resultater
og udgoer ikke en kryptografisk autenticitetsgaranti.


### prepare_revision_context()

Understoetter nu revisionsgrundlag fra baade:

- Oprindelige AI-genererede testfacit.
- Deterministisk beregnede testfacit.

Ved deterministisk validering anvendes den effektive
testpakke som grundlag for fejldiagnosen.

Oprindelige og effektive fingerprints bevares.


### diagnose_analysis_method_failure()

AI-baseret fejldiagnose er fortsat tilladt.

Diagnosen modtager det effektive deterministiske
testgrundlag, naar dette er anvendt.

Diagnoserapporten dokumenterer nu baade det
oprindelige og effektive testgrundlags fingerprints.

Diagnosen er et revisionsforslag, ikke en godkendelse.

Ingen automatisk aendring af analyseprogram,
kontrolplan eller faglige kontrakter.


### recalculate_test_expectations()

Den eksisterende AI-baserede genberegning bevares
af hensyn til bagudkompatibilitet.

AI-baseret genberegning af allerede deterministisk
beregnede testfacit er eksplicit blokeret.

Ved afvigelser skal analyseprogrammet og det
faglige kontrolgrundlag undersoeges.

Kontrolfacit maa ikke tilpasses alene for at
faa et analyseprogram til at bestaa.


### Funktionstest med fejlbehaeftet analyseprogram

Analyseprogrammet blev midlertidigt erstattet
med et program, som altid returnerer en tom liste.

Resultat:

- 5 bestaaede analysetests.
- 4 fejlede analysetests.
- 3 oprindelige afvigende testfacit.
- Deterministisk revisionsgrundlag accepteret.
- Alle fire fejlede tests identificeret.
- AI-genberegning blokeret.
- 0 AI-kald.
- Samlet terminaltid: 1.10 sekunder.
- Oprindelige kandidatfiler uaendret.

En tidligere fejlplacering af beskyttelseslogikken
blev identificeret og rettet under udviklingen.

Permanente tests sikrer nu baade tilladt AI-diagnose
og blokeret AI-genberegning.

Permanente regressionstests:

tests/test_roerbot_control_revision.py

31/31 bestaaet.


## 6. Deterministisk revision af tidligere AI-facit

Ny funktion i MethodRevision:

recalculate_test_expectations_deterministically()

Graenseflade:

- question
- dataset_schema
- evidence
- program
- review
- control_plan

Ansvar:

- Validere det oprindelige revisionsgrundlag.
- Genbruge prepare_control_expectations().
- Genberegne samtlige testfacit.
- Dokumentere foreslaaede aendringer.
- Bevare testdata, parametre og kontrakter.
- Kontrollere fingerprints og integritet.
- Returnere et selvstaendigt revisionsforslag.

Ingen AI-kald.
Ingen sandbox-eksekvering under revisionen.
Ingen automatisk revision.
Ingen permanent lagring.

Alle tests genberegnes, ikke kun tidligere fejlede tests.

Et tidligere bestaaet testresultat er ikke bevis for,
at det oprindelige testfacit var korrekt.

Revisionen dokumenterer derfor ogsaa aendringer af
tidligere bestaaede testfacit.

Efterfoelgende metodevalidering skal genberegne
kontrolfacit og ikke blot stole paa revisionsforslaget.


### Funktionstest

Oprindelig metodevalidering:

- 6 bestaaede tests.
- 3 fejlede tests.

Deterministisk revision:

- 9 testfacit genberegnet.
- 3 testfacit foreslaaet aendret.
- 3 tidligere fejlede testfacit korrigeret.
- 0 tidligere bestaaede testfacit aendret.
- 0 AI-kald.
- 0 sandbox-kald under revisionen.
- Revisionstid: 0.022426 sekunder.

Efterfoelgende metodevalidering:

- 9 bestaaede tests.
- 0 fejlede tests.

Samlet terminaltid: 1.70 sekunder.

Oprindelige kandidater og revisionsinput bevaret.

Resultatkontrakten blev eksplicit tilpasset i en
midlertidig testkopi inden funktionstesten.

Kontrakttilpasningen var ikke en del af den
automatiske revisionsfunktion.


### Afsløring af tidligere skjulte programfejl

Permanente regressionstests demonstrerer et scenarie,
hvor et analyseprogram og et oprindeligt AI-facit
er enige om et forkert resultat.

Den deterministiske revision identificerer baade:

- Et forkert facit i en tidligere fejlet test.
- Et forkert facit i en tidligere bestaaet test.

Den efterfoelgende validering afsloerer dermed en
tidligere skjult programfejl.

Antallet af bestaaede tests er ikke alene et
tilstraekkeligt kvalitetsmaal.

Permanente regressionstests:

tests/test_roerbot_expectation_revision.py

24/24 bestaaet.


## 7. Samlet regressionstest

Tidligere regressionstests:              225
ExpressionTypeValidation:                 39
AnalysisControlPlanner:                   32
ControlIntegration:                       19
ControlRevision:                          31
ExpectationRevision:                      24

Samlet:                                  370

Resultat: 370/370 BESTAAET.

De permanente tests anvender syntetiske data og
simulerede AI-svar, hvor relevant.

De separate funktionstests anvender rigtig
sandbox-eksekvering.


## 8. Bevaret udviklingsgrundlag

Oprindelig parameteriseret kandidat:

/home/media/.local/state/roerbot/development/2026-11-27/
roerbot_parameterized_candidate_7qh4bg7d.json

Manuelt udarbejdet kontrolkandidat:

/home/media/.local/state/roerbot/development/2026-12-03/
roerbot_manual_control_candidate_epalzc6q.json

Begge filer blev anvendt i dagens funktionstests.

Begge filer blev verificeret uaendrede.

Udviklingskandidater skal ikke indgaa i Git.


## 9. Implementeret, testet og ikke godkendt

IMPLEMENTERET:

- Statisk typevalidering.
- Deklarative kontrolplaner.
- Deterministisk evaluering.
- Integration i MethodValidation.
- Integration i MethodRevision.
- Deterministiske revisionsforslag.
- Sporbarhed og integritetskontrol.

TESTET:

- 370 permanente regressionstests.
- Integreret sandbox-validering.
- Afvisning af fejlbehaeftet analyseprogram.
- Deterministisk revision af tidligere testfacit.
- Bevarelse af oprindelige kandidater.

IKKE FAERDIGIMPLEMENTERET:

- Faglig kontrol af resultatkontraktens gennemfoerlighed.
- Fuldt automatisk generering af accepterede kontrolplaner.
- Integration i MethodReview.
- Automatisk revision af analyseprogrammer.
- Parameterbaseret permanent metodehukommelse.
- Genanvendelse paa tvaers af projekter.
- Samlet automatisk orkestrering.

Den gennemfoerte funktionstest anvendte en manuelt
udarbejdet kontrolplan.

Der er endnu ikke demonstreret en fuldt automatisk
genereret og accepteret kontrolplan fra AI.

Ingen automatisk faglig godkendelse.
Ingen automatisk permanent metodeindlaering.
Ingen produktionssikkerhedsgodkendelse.


## 10. Kendte begraensninger og udestaaender

- Null-haandtering skal afklares fagligt inden
  resultatkontrakten fastlaegges.
- Numeriske domaener, enheder og praecision kraever
  yderligere kontrol.
- Parameterreferencer alene beviser ikke, at en
  parameter har en reel effekt paa beregningen.
- Kontrolplanens faglige betydning er ikke bevist
  gennem strukturel validering.
- To beregningsmetoder kan dele samme faglige fejl.
- Revisionsrapportens interne fingerprints er
  konsistenskontrol, ikke autenticitetskontrol.
- Resultatkontrakten skal beskyttes mod skjulte
  aendringer under revision.
- Eksisterende analyseprogrammer skal gennemgaas for
  skjulte parameterstandardvaerdier og brede
  exception-handlere.
- Integrationen i permanent metodehukommelse skal
  have eksplicitte afvisningsregler for endnu
  ikke understøttede revisionsgrundlag.
- Legacy-validering og AI-genberegning maa ikke
  anvendes som skjult fallback.


## 11. Fortsaettelsespunkt

Naeste udviklingsetape:

1. Etabler faglig og teknisk gennemfoerlighedskontrol
   af resultatkontrakten inden programgenerering.

2. Afklar nullable resultatfelter, manglende
   identifikationsnumre og datakvalitetsregler.

3. Forbedr ControlPlanners strukturerede fejlfeedback
   og demonstrer automatisk generering af en gyldig
   kontrolplan uden manuel konstruktion.

4. Integrer kontrolplanlaegning og deterministiske
   testfacit i MethodReview.

5. Etabler kontrolleret revision af analyseprogrammer.

6. Implementer parameterbaseret metodehukommelse
   og genanvendelse paa tvaers af projekter.

7. Etabler samlet backend-orkestrering.

Eksisterende planlaegningsfunktionalitet skal bevares.

Rørbot skal paa sigt kunne vaelge semantisk mellem
hurtig informationsudtraekning, undersoegende analyse
og eksisterende planlaegningsfunktionalitet.

Ingen for tidlig integration i brugerfladen.

Udviklingen fortsaetter fra backend med
370 bestaaede permanente regressionstests.

---

# Supplerende udviklingsetape 2026-12-04

## ResultContractFeasibility

Fil:
backend/roerbot_result_contract_feasibility.py

Version: 1.0-development

Offentlig graenseflade:

assess_result_contract_feasibility()

Argumenter:

- dataset_schema
- result_contract
- parameter_contract
- table
- predicate
- projection

### Ansvar

- Kontrollere resultatkontraktens tekniske
  gennemfoerlighed.
- Genbruge eksisterende deklarative udtryk.
- Genbruge ExpressionTypeValidation.
- Kontrollere filterudtrykkets datatype.
- Udlede non-null-garantier fra filterudtrykket.
- Kontrollere projektionernes fuldstaendighed.
- Identificere nullable-konflikter.
- Identificere datatypekonflikter.
- Rapportere flere samtidige feltkonflikter.
- Dokumentere beregningsgrundlagets fingerprints.

Ingen AI-kald.
Ingen databaseadgang.
Ingen sandbox-eksekvering.

### Arkitekturprincipper

ResultContract kontrollerer kontraktens struktur.

ResultContractFeasibility kontrollerer kontraktens
tekniske gennemfoerlighed i forhold til konkrete
deklarative beregningsregler og kildedatatyper.

De to ansvarsomraader holdes adskilt.

Gennemfoerlighedskontrollen maa aldrig automatisk
aendre resultatkontrakten, filterreglerne eller
resultatprojektionerne.

Teknisk gennemfoerlighed er ikke det samme som
faglig korrekthed.

En relevant installation maa eksempelvis ikke
udelades alene for at undgaa en konflikt med
et obligatorisk identifikationsfelt.

### Statusvaerdier

technically_feasible:
    Ingen identificerede tekniske konflikter
    inden for komponentens nuvaerende omfang.

needs_clarification:
    En eller flere konflikter kraever afklaring.

unsupported:
    Analysetypen ligger uden for komponentens
    nuvaerende understøttelse.

### Funktionstest

Anvendte den tidligere bevarede parameteriserede
metodekandidat og manuelt udarbejdede kontrolplan.

Tre varianter:

1. Oprindelig resultatkontrakt med obligatorisk
   installationsnummer.

   Resultat: needs_clarification.

2. Justeret resultatkontrakt med nullable
   installationsnummer.

   Resultat: technically_feasible.

3. Oprindelig resultatkontrakt med ekstra
   non-null-filter paa installationsnummer.

   Resultat: technically_feasible.

Den tredje variant demonstrerer forskellen mellem
teknisk gennemfoerlighed og faglig korrekthed.

Et ekstra filter kan goere kontrakten teknisk
gennemfoerlig, men samtidig skjule relevante
datakvalitetsproblemer.

Ingen automatisk faglig godkendelse.

### Permanente regressionstests

Fil:
tests/test_roerbot_result_contract_feasibility.py

Nullability og datagarantier:              10
Datatyper og projektioner:                   9
Filtervalidering:                            5
Understoettede resultattyper:                3
Ugyldigt inputgrundlag:                      4
Integritet og uafhaengighed:                 8

Samlet:                                     39

Resultat: 39/39 BESTAAET.

Eksekveringstid: 0.014 sekunder.

### Samlet regressionstest

Tidligere regressionstests:                370
ResultContractFeasibility:                  39

Samlet:                                    409

Resultat: 409/409 BESTAAET.

### Kendte begraensninger

Komponenten understoetter i denne version:

- Raekkeorienterede records-resultater.
- En valgt kildetabel.
- Deklarative filterudtryk.
- Deklarative resultatprojektioner.
- Parameterbaserede udtryk.

Foelgende er endnu ikke implementeret:

- Generelle joins.
- Aggregeringer.
- Scalar-, record- og grouped-analyser.
- Faglig vurdering af filterregler.
- Systematisk kontrol af enheder.
- Fuldstaendig kontrol af numeriske domaener.
- Automatisk generering af beregningsbeskrivelser.
- Automatisk kontraktrevision.

En teknisk gennemfoerlig kontrakt er ikke bevis
for, at alle mulige beregninger kan gennemfoeres.

Eksempelvis kan division med nul fortsat kraeve
saerskilt kontrol.

Komponenten er endnu ikke integreret i QueryRunner,
AnalysisPlanner eller MethodReview.

Der er ingen automatisk metodegodkendelse,
permanent indlaering eller produktionsgodkendelse.


## Opdateret fortsaettelsespunkt

Naeste udviklingssession begynder med etablering
af den deklarative beregningsbeskrivelse inden
generering af analyseprogrammet.

Undersoeg foerst, hvordan eksisterende bindinger,
evidens, ControlPlanner og resultatkontrakter
kan genbruges.

Undgaa parallelle beskrivelser af de samme
faglige beregningsregler.

Den fremtidige gennemfoerlighedskontrol placeres
efter prepare_analysis_dataset_schema() og inden
create_analysis_program() i plan_general_analysis().

Integration maa ikke indfoere skjult fallback
eller automatisk aendre faglige kontrakter.

Prioriteret raekkefoelge:

1. Deklarativ beregningsbeskrivelse.
2. Faglig vurdering af kontraktens gennemfoerlighed.
3. Kontrolleret afklaring af kontraktkonflikter.
4. Automatisk generering af gyldige kontrolplaner.
5. Integration i QueryRunner og MethodReview.
6. Kontrolleret revision af analyseprogrammer.
7. Parameterbaseret metodehukommelse.
8. Genanvendelse paa tvaers af projekter.
9. Samlet backend-orkestrering.

Udviklingen fortsaetter fra backend med
409 bestaaede permanente regressionstests.

---

# Udviklingsstatus 2026-12-04 – afsluttende session

## Samlet status

Den deklarative analysearkitektur er videreudviklet
med en fælles analysespecifikation, deterministisk
gennemførlighedskontrol og implementering af
eksplicitte datakvalitetsregler.

Samlet regressionstest: 574/574 bestået.

Ved dagens begyndelse: 225 regressionstests.
Ved dagens afslutning: 574 regressionstests.
Tilføjet i dagens udvikling: 349 tests.

Komponenterne er udviklet og testet i udviklingsmiljøet.

Der er ikke givet produktionsgodkendelse.

## 1. ResultContractFeasibility

Fil:
backend/roerbot_result_contract_feasibility.py

Version: 1.0-development

Primær grænseflade:
assess_result_contract_feasibility()

Ansvar:

- Kontrollere beregningsgrundlagets tekniske
  gennemførlighed.
- Kontrollere filterudtrykkets type og null-sikkerhed.
- Udlede garanterede non-null-kildefelter.
- Kontrollere resultatprojektionens datatyper.
- Identificere konflikter med resultatkontraktens
  nullable-krav.
- Rapportere konflikter uden automatisk kontraktændring.

Komponenten anvender ikke AI, sandbox eller C5.

Permanent regressionstest: 39 tests.

Tidligere commit:
f9496bc Implement result contract feasibility
assessment with regression tests

## 2. AnalysisSpecification

Fil:
backend/roerbot_analysis_specification.py

Version: 1.3-development

Primære grænseflader:

- prepare_analysis_specification()
- create_analysis_specification()

Ansvar:

- Etablere et fælles fagligt beregningsgrundlag.
- Samle verificerede og foreløbige kildeoplysninger.
- Fastlægge beregningskriterier.
- Beskrive datakvalitetsregler.
- Fastlægge parameterkontrakt inden programgenerering.
- Bevare resultatkontrakten.
- Registrere antagelser og uafklarede forhold.
- Fingerprinte specifikation og kontrakter.

Aktuelle parameterværdier opbevares separat fra
selve analysespecifikationen.

AI-generering af specifikation er implementeret.

Den deterministiske specifikationsvalidator
kontrollerer strukturen, men beviser ikke den
samlede faglige korrekthed.

### Datakvalitetsregler

Hver regel beskriver:

- source_field
- null_handling
- zero_is_missing
- reason
- scope, når anvendelsesområdet er angivet

Tilladte værdier for null_handling:

- preserve_null
- exclude_with_reason
- block_analysis
- not_applicable
- unresolved

Tilladte værdier for scope:

- all_rows
- conditional
- unresolved

Ældre regler uden scope accepteres fortsat,
men må ikke automatisk generere globale filtre.

Et eksplicit uafklaret scope medfører behov
for faglig afklaring.

Scope er endnu ikke obligatorisk håndhævet
for samtlige nye AI-genererede regler.

Betingede regler kræver yderligere udvikling,
før de kan implementeres deterministisk.

### Tests

test_roerbot_analysis_specification.py:
50 tests.

test_roerbot_specification_planning.py:
43 tests.

## 3. AnalysisControlPlanner

Fil:
backend/roerbot_analysis_control_planner.py

Version: 1.7-development

Primære grænseflader:

- validate_control_plan_structure()
- validate_control_plan()
- assess_control_candidate()
- create_control_plan()
- create_control_plan_from_specification()
- evaluate_control_plan()

### Adskillelse mellem struktur og gennemførlighed

En strukturelt gyldig kandidat kan indeholde
tekniske konflikter med resultatkontrakten.

Strukturel godkendelse er ikke det samme som
eksekveringsgodkendelse.

Kandidattilstanden tillader derfor komplette
beregningskandidater med tekniske konflikter.

Den eksisterende strenge kontrolplanvalidator
bevares og skal fortsat bestås inden eksekvering.

### Kontrolleret strukturel revision

Ved en strukturel fejl kan ControlPlanner
foretage maksimalt én yderligere AI-forespørgsel.

Revisionsgrundlaget indeholder:

- Oprindelig kontekst.
- Afvist kontrolkandidat.
- Konkret strukturel valideringsfejl.

Resultatkontraktkonflikter udløser ikke
automatisk strukturel revision.

Revisionsmekanismen har ikke adgang til
analyseprogrammet, tidligere testfacit eller
aktuelle analyseresultater.

Revisionens faglige betydningsbevarelse er
ikke fuldstændigt bevist.

### Integration med AnalysisSpecification

create_control_plan_from_specification()
genvaliderer analysespecifikationen og
kontrollerer dens fingerprints.

Kriterier, datakvalitetsregler, antagelser
og øvrigt fagligt grundlag videregives
til ControlPlanner.

Det separate objekt med aktuelle
parameterværdier videregives ikke.

Spørgsmålet kan dog fortsat indeholde
konkrete parameterværdier.

Specifikationen videregives gennem den
eksisterende evidensgrænseflade og optager
derfor én plads i evidensgrænsen.

Den oprindelige AI-kandidat bevares.

Den endelige tekniske vurdering baseres
på den deterministisk afledte kandidat.

### Tests

test_roerbot_analysis_control_planner.py:
32 tests.

test_roerbot_control_candidate.py:
45 tests.

## 4. DataRuleCompiler

Fil:
backend/roerbot_data_rule_compiler.py

Version: 1.0-development

Primær grænseflade:
compile_data_rules()

Ansvar:

- Implementere eksplicitte, ubetingede null-regler.
- Bevare den oprindelige AI-kandidat.
- Generere en separat, afledt kontrolkandidat.
- Registrere hver transformation.
- Genvalidere den afledte kandidat.
- Bevare resultatkontrakt og projektion uændret.

Automatisk null-filtrering kræver:

    null_handling == "exclude_with_reason"
    scope == "all_rows"

Andre regler medfører ikke automatisk
tilføjelse af globale null-filtre.

Nye null-kontroller placeres før det oprindelige
filter, som bevares som et selvstændigt deludtryk.

Dette sikrer, at null-kontrollen evalueres
inden operationer, der kræver en værdi.

Eksisterende sikre null-garantier genbruges.

Ved et teknisk ugyldigt filter kan compileren
konservativt tilføje redundante null-kontroller.

Gentagen kompilering er testet for idempotens.

Compileren ændrer ikke Python-kode og foretager
ingen faglige beslutninger.

Ingen AI-kald, sandbox-kald eller databaseadgang.

### Begrænsninger

- Understøtter aktuelt enkelt-tabel-analyser.
- Betingede regler implementeres ikke automatisk.
- zero_is_missing implementeres ikke automatisk.
- block_analysis implementeres ikke automatisk.
- preserve_null medfører ikke nye filtre, men
  compileren beviser endnu ikke, at AI har
  undladt uberettiget filtrering.
- Samlet faglig regeloverensstemmelse er ikke bevist.
- Eksisterende størrelses- og dybdegrænser for
  deklarative udtryk gælder fortsat.
- Genbruger aktuelt den private validator
  _validate_data_rules().

Permanent regressionstest:
test_roerbot_data_rule_compiler.py: 27 tests.

## 5. Integreret kontrolproces

Den følgende delproces er implementeret og testet:

    AnalysisSpecification
        |
        v
    AI ControlPlanner
        |
        v
    DataRuleCompiler
        |
        v
    ResultContractFeasibility
        |
        v
    Teknisk vurdering

En eventuel faglig kontraktkonflikt skal
fortsat afklares, før processen fortsætter.

Der er endnu ikke etableret en samlet
automatisk analyseorkestrering, som forbinder
alle komponenterne med QueryRunner,
programgenerering, MethodReview, eksekvering
og metodehukommelse.

## 6. Funktionstest med V167310

Testspørgsmålet omhandler installationer med
strømpeforing filt, hvor den absolutte forskel
mellem oprindelig og opmålt ledningslængde
overstiger en parameteriseret grænseværdi.

Anvendte C5-felter:

- ETPROKONTROL.INSTEJER
- ETPROKONTROL.EKSLEDLXNGDE
- ETPROKONTROL.LEDNINGLXNGDE
- ETPROKONTROL.POSITIONTXT

Testen anvender gemt udviklingsgrundlag,
ikke aktuelle produktionsregistreringer.

Lokal reference:

~/.local/state/roerbot/development/2026-12-03/
roerbot_manual_control_candidate_epalzc6q.json

Resultatkontrakten indeholder bevidst et
obligatorisk installationsnummer, selv om
den faglige specifikation kræver bevarelse
af relevante installationer uden nummer.

### Observeret AI-adfærd

Mistral gentog ved flere forsøg en fejl,
hvor nullable INSTEJER blev sammenlignet
uden en forudgående null-kontrol.

Forbedringer af prompten og indførelse af
en fælles analysespecifikation forbedrede
den faglige forståelse, men fjernede ikke
konsekvent den tekniske fejl.

DataRuleCompiler blev derfor etableret
som en generel deterministisk løsning.

Der er ikke indført særbehandling af
V167310 eller INSTEJER i compileren.

### Selvstændig compilerfunktionstest

Resultat: BESTÅET.

- Oprindeligt filter ugyldigt.
- Tre eksplicitte null-kontroller tilføjet.
- Afledt filter teknisk gyldigt.
- Forventet NULLABILITY_CONFLICT identificeret.
- Oprindelig kandidat bevaret.
- Resultatkontrakt uændret.
- Gentagen kompilering ændrer intet.
- AI-kald: 0.
- Sandbox-kald: 0.
- Compilerens behandlingstid: 0,003582 sekunder.

### Integreret AI-funktionstest

AnalysisSpecification 1.3-development.
ControlPlanner 1.7-development.
DataRuleCompiler 1.0-development.

Resultat: BESTÅET.

- Mistral genererede en komplet kontrolkandidat.
- Den oprindelige kandidat manglede sikker
  null-kontrol af INSTEJER.
- Compileren tilføjede tre indledende kontroller.
- Afledt filter bestod typevalideringen.
- Forventede non-null-garantier blev identificeret.
- Konflikten omkring installationsnummer blev
  rapporteret som NULLABILITY_CONFLICT.
- Oprindelig AI-kandidat blev bevaret.
- Specifikation og resultatkontrakt var uændrede.
- Ingen automatisk eksekvering.
- Ingen strukturel AI-revision nødvendig.

Målte behandlingstider:

- AI-kald: 1.
- AI-tid: 5,475163 sekunder.
- Compiler: 0,003503 sekunder.
- Samlet intern tid: 5,482875 sekunder.
- Samlet terminaltid: 6,12 sekunder.

Tiderne er enkeltmålinger og ikke en generel
ydelsesgaranti.

### Produktionsdata

Brugeren har ændret installationsejere på
V167310 den 3. december 2026.

Historiske analyseresultater må derfor ikke
betragtes som aktuelt facit.

Ved næste live analyse skal aktuelle C5-data
hentes, og facit skal etableres på ny.

Syntetiske regressionstests påvirkes ikke
af ændringerne i produktionsdata.

## 7. Arkitektonisk princip

AI fastlægger faglige beregningsregler.

Python implementerer entydige, eksplicit
fastlagte regler deterministisk.

Python foretager teknisk validering.

Faglige konflikter rapporteres og afklares.

Validatorer må ikke svækkes for at acceptere
et AI-genereret resultat.

Oprindelige kandidater, afledte kandidater,
kontrakter og transformationshistorik skal
kunne dokumenteres.

## 8. Erfaringsbaseret læring

Nyt prioriteret udviklingsområde.

Brugeren har påpeget, at Mistral gentager
tidligere fejl, selv om Rørbot skal være
et lærende system.

Den eksisterende KnowledgeCatalog og den
første metodehukommelse er ikke endnu
integreret som vedvarende teknisk og
procesorienteret erfaringshukommelse i
den nye analyseproces.

Enkeltstående revisioner bliver derfor
ikke automatisk til erfaringer, som
genbruges ved senere analyser.

Dette skal ændres.

### Fire typer viden

1. Dataviden.
   Betydning af tabeller, felter og relationer.

2. Faglig metodeviden.
   Beregningsmetoder og faglige kriterier.

3. Teknisk erfaringsviden.
   Fejltyper, årsager, løsninger og begrænsninger.

4. Procesviden.
   Valg af arbejdsform og anvendelse af
   deterministiske komponenter.

### Ønskede egenskaber

Erfaringsmekanismen skal kunne:

- Registrere observerede fejl.
- Klassificere fejlens tekniske karakter.
- Skelne observationer fra bekræftede årsager.
- Registrere foreslåede løsninger.
- Registrere verificerede løsninger.
- Dokumentere testresultater.
- Registrere løsningens anvendelsesområde.
- Genfinde relevante erfaringer ved nye opgaver.
- Undgå ophobning af dubletter.
- Beskytte verificeret viden.
- Håndtere forældede erfaringer.
- Måle om erfaringerne forbedrer systemets adfærd.

Erfaringer skal ikke blot vedhæftes alle
AI-prompts ukritisk.

De skal anvendes selektivt, hvor de er relevante
for den aktuelle beslutning eller opgave.

Rørbot må ikke selv ændre sin Python-kode,
svække validatorer eller ændre verificerede
faglige regler uden godkendelse.

### Første læringseksempel

Observeret fejlklasse:

UNGUARDED_NULLABLE_VALUE

Generel erfaring:

Numeriske operationer og sammenligninger af
nullable kildefelter kræver sikre, forudgående
non-null-garantier.

Eksplicitte, ubetingede udelukkelsesregler
kan implementeres deterministisk gennem
DataRuleCompiler.

Erfaringen må ikke begrænses til INSTEJER
eller til et bestemt projekt.

### Læring skal testes

Der skal etableres særskilte tests af:

- Registrering af fejl og erfaringer.
- Genfinding af relevante erfaringer.
- Genbrug på andre tabeller og felter.
- Beskyttelse mod ukorrekt eller uverificeret læring.
- Fald i gentagne fejl.
- Antal nødvendige AI-kald.
- Behandlingstid.
- Bevarelse af faglig korrekthed.

Dette udviklingsområde er endnu ikke implementeret.

## 9. Præcist fortsættelsespunkt

Næste udviklingssession skal begynde med
arkitektur og integration for vedvarende
erfaringsbaseret læring.

Undersøg først eksisterende:

- KnowledgeCatalog.
- KnowledgeService.
- roerbot_knowledge_tools.py.
- roerbot_memory_writer.py.
- roerbot_analysis_method_memory.py.
- Eksisterende verifikations- og historikmekanismer.

Fastlæg derefter hvordan tekniske fejl og
verificerede erfaringer kan registreres,
genfindes og anvendes uden at etablere
unødvendige parallelle videnssystemer.

Ingen nye implementeringer af læringssystemet
er foretaget i denne session.

Efter læringsarkitekturen fortsættes med:

1. Faglig kontraktafklaring.
2. Uafhængig programgenerering fra den fælles
   analysespecifikation.
3. Integration med MethodReview.
4. Parameteriseret metodehukommelse.
5. Samlet backend-orkestrering.
6. Live accepttests med aktuelle C5-data.
7. Integration med eksisterende Rørbot-UI.

## 10. Afsluttende verificering

Samlet regressionstest: 574/574 bestået.

Ingen kendte fejl i den afsluttende testkørsel.

Beståede regressionstests dokumenterer
de definerede testegenskaber, men er ikke
en garanti for fuldstændig faglig korrekthed,
produktionssikkerhed eller fejlfri AI-adfærd.

Udviklingsstatus:
IMPLEMENTERET OG TESTET I UDVIKLINGSMILJØ.

Produktionsstatus:
IKKE GODKENDT.