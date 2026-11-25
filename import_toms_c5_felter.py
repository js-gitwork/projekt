#!/usr/bin/env python3
"""Import af Toms C5-feltdokumentation til KnowledgeCatalog.

Tørkørsel som standard.
--apply gemmer nye vidensposter i én transaktion.

Ingen skrivning til C5 eller projektdata.
Eksisterende vidensposter og historik bevares.
"""

from __future__ import annotations

import argparse
from collections import Counter

from projektstyring.backend.database.connection import (
    SessionLocal,
)
from projektstyring.backend.knowledge_service import (
    KnowledgeService,
    _is_documented_field_dictionary,
)
from projektstyring.backend.repositories.knowledge_repository import (
    KnowledgeRepository,
)
from projektstyring.backend.c5_sync.reader import connect


SOURCE_KEY = "c5"

TYPE_IDS = {
    "STR": 0,
    "INT": 1,
    "REAL": 2,
    "DATE": 3,
    "ENUM": 4,
}

EXPECTED_COUNTS = {
    "ETPROKONPOST": 69,
    "ETPROKONTROL": 166,
    "PROJTABLE": 121,
}

SOURCE_HASHES = {
    "ETPROKONPOST": (
        "9940fc654ee471e31ac73f0324b4bb00d92e94f3de"
        "73294400fd2d2d3d913a3c"
    ),
    "ETPROKONTROL": (
        "1fafe7af18af9000143a339e047ab42f2e9d1f3fed"
        "53602fa5d04aba7b57eaef"
    ),
}

SOURCE_TITLE = "Toms C5-feltoversigt, 2026-11-12"


# Format:
# FELTNAVN|DATATYPE|LEDETEKST|ENUM-DEFINITION

FIELD_DATA = {

    "ETPROKONPOST": """
PROJNUMBER|STR|Projekt|
REFID|INT|RefID|
LINENUMBER|REAL|Linienr|
STIKNUMMER|STR|Stik-nr.|
ETPROUNDERSXG|ENUM|Undersøg.type|0="", 1=Logisk - Tegning, 2=Afprøvet vand el. lign, 3=Lyd,   4=Kan ikke afprøves, 5=Afproppet, 6=Ender i jord, 7=Stik-TV
TVMXL|REAL|TV-mål|
STIKPLACERINGTOP|REAL|Stikplacering Top|
URREFERENCEBUND|REAL|Ur-reference Bund|
BRXND1AFLXSTMXL|REAL|Brønd 1 aflæst|
BRXND2AFLXSTMXL|REAL|Brønd 2 aflæst|
FACTOR|REAL|+/- faktor|
VURDERING|STR|Vurdering|
GENXBNES|ENUM|Genåbnes|0=Nej, 1=Ja
TILSYNDATO|DATE|Tilsyn dato|
TILSYNSIGNATUR|STR|Tilsyn sign.|
PRIKKETDATO|DATE|Prikket dato|
PRIKKETSIGNATUR|STR|Prikket sign.|
FXRDIGDATO|DATE|Færdig dato|
FXRDIGSIGNATUR|STR|Færdig sign.|
PROUNDERLOGISK|ENUM|Logisk Tegning|0=Nej, 1=Ja
PROUNDERVAND|ENUM|Afprøv.m/vand|0=Nej, 1=Ja
PROUNDERLYD|ENUM|Lyd|0=Nej, 1=Ja
PROUNDERSTIKTV|ENUM|Stik TV|0=Nej, 1=Ja
MXLRETNING|INT|Målt|
STRVXRDI|STR|STR|
PROBESTILTVAND|ENUM|Bestilt.vand|0=Nej, 1=Ja
PROBESTILTTV|ENUM|Bestilt.TV|0=Nej, 1=Ja
KONSTRUKTION|STR|Konstruktion|
AFSTHLSKEL|STR|Afst.HL-Skel|
TVINSPLGD|STR|TV-Insp.Lgd|
TVINSPFRA|STR|TV-Insp.Fra|
TVINSPTIL|STR|TV-Insp.Til|
FORARBEJDETIMER|REAL|Forarb.Timer|
FORARBEJDEINITIAL|STR|Forarb.Init.|
INSTALTIMER|REAL|Inst.Timer|
INSTALINITIAL|STR|Inst.Init.|
RENOVBEM|STR|Renov.bem.|
KONSTGR|ENUM|GR|0=Nej, 1=Ja
KONSTPH|ENUM|PH|0=Nej, 1=Ja
KONSTPVC|ENUM|PVC|0=Nej, 1=Ja
KONSTDIM|STR|Dim.|
STIKKH|ENUM|Kort hat|0=Nej, 1=Ja
STIKLH|ENUM|Lang hat|0=Nej, 1=Ja
STIKST|ENUM|Strømpe|0=Nej, 1=Ja
STIKOM|ENUM|Omega|0=Nej, 1=Ja
GODKEND1|DATE|Godk.LH/LH|
GODKEND2|DATE|Godk.ST/OM|
SPULERRENSTIMER|REAL|SpulerRens Timer|
SPULERRENSINIT|STR|SpulerRens Init.|
SPULERRODTIMER|REAL|SpulerRod Timer|
SPULERRODINIT|STR|SpulerRod Init.|
INSTALTIMER2|REAL|Inst.timer 2|
INSTALINITIAL2|STR|Inst.Init.2|
RENOVLNG|REAL|Renov.længde|
SKELBRXNDFRI|ENUM|Skelbrønd fri|0=Nej, 1=Ja
GODKEND3|DATE|Godkend3|
FORUNDERTVINSP|REAL|Forund.TV|
FORUNDERTIMER|REAL|Forund.Timer|
STIKBRXND|ENUM|Brøndskud|0=Nej, 1=Ja
FORARBEJDEROD|REAL|ForarbejdeRod|
FORARBEJDEHXJTTRYK|REAL|ForarbejdeHøjttryk|
FORARBEJDECUTTER|REAL|ForarbejdeCutter|
STIKDIM|ENUM|Stik-dim.|0="", 1=Ø100, 2=Ø150, 3=Andet
STIKPLACERINGTOPRENOV|REAL|Stik.plac.renov|
URREFERENCEBUNDRENOV|REAL|Ur-ref. bund renov.|
BRXND1AFLXSTMXLRENOV|REAL|Brønd 1 aflæst renov.|
BRXND2AFLXSTMXLRENOV|REAL|Brønd 2 aflæst renov|
PUNKTREPARATION|ENUM|Punkt-rep.|0=Nej, 1=Ja
GODKENDPKT|DATE|Godk.pkt.|
""",

    "ETPROKONTROL": """
PROJNUMBER|STR|Projekt|
LINENUMBER|REAL|Linienr|
POSITION|REAL|Position|
INSADRESSE|STR|Inst.adr.|
BRXND1|STR|Brønd 1|
BRXND2|STR|Brønd 2|
EKSLEDPROFIL|ENUM|Profil|0=Ø, 1=Æ, 2=V
EKSLEDDIMM|REAL|Dimm.|
EKSLEDMAT|STR|Mat.|
EKSLEDLXNGDE|REAL|Længde|
DYBDEBRXND1|REAL|Dybde brønd 1|
DYBDEBRXND2|REAL|Dybde brønd 2|
SAMOPGR|REAL|Opgr.|
SAMGENR|REAL|Genr.|
SAMGRPH|REAL|GR/PH|
SAMXBNES|REAL|Åbnes|
SAMCUTTER|REAL|Cutter|
SAMSPULER|REAL|Spuler|
SAMRODSK|REAL|Rodsk|
NYLEDPROFIL|ENUM|Ny profil|0=Ø, 1=Æ, 2=V
NYLEDDIM|REAL|Ny dim.|
NYLEDTVLXNGDE|REAL|TV-lgd.|
TVINSRBB|REAL|RB B|
TVINSRBF|REAL|RB F|
TVINSDE|REAL|DE|
TVINSFL|REAL|FL|
TVINSSTIKOS1|REAL|OS1|
TVINSSTIKOS2|REAL|OS2|
TVINSSTIKOS3|REAL|OS3|
UDBUDPOSTNR|STR|Post nr.|
UDBUDTEGNING|STR|Tegn nr.|
TRAFIK|ENUM|Trafik|0="", 1=TG, 2=MID, 3=LET
BRXND1DIAMETER|ENUM|Br.1 Diameter|0="", 1="1", 2="1,25"
BRXND1DYBDE|REAL|Br.1 Dybde|
LEDNING1PROFIL|ENUM|Ledning 1 profil|0=Ø, 1=Æ, 2=V
LEDNING1DIMALODRET|REAL|Dim A|
LEDNING1DIMBVANDRET|REAL|Dim B|
LEDNING1MATERIALE|ENUM|Materiale|0="", 1="Bt", 2="Ler", 3="Andet"
BRXND2DIAMETER|ENUM|Br.2 Diameter|0="", 1="1", 2="1,25", 3="Andet"
BRXND2DYBDE|REAL|Br.2 Dybde|
LEDNING2PROFIL|ENUM|Ledning 2 profil|0=Ø, 1=Æ, 2=V
LEDNING2DIMALODRET|REAL|Dim A|
LEDNING2DIMBVANDRET|REAL|Dim B|
LEDNING2MATERIALE|ENUM|Ledning 2 materiale|0="", 1="Bt", 2="Ler", 3="Andet"
LEDNINGLXNGDE|REAL|Længde|
ADVBEBOER|DATE|Adv.beboer|
RENSLEDSPULERTIMER|REAL|Rens/spuler|
RENSLEDRODSK|REAL|Rens.rodsk|
RENSLEDSLIBANTAL|REAL|Rens.slib (Antal)|
RENSLEDSLIBTIMER|REAL|Rens.slib (Timer)|
STIKMXLINGTOTAL|REAL|Stik total|
STIKMXLINGÅBNES|REAL|Stik åbnes|
TVKONTROLGODKENDT|STR|TV-kontrol godkendt (initialer)|
FORARBEJDETIMER|REAL|Forarb.timer|
FORARBEJDEUDFXRT|DATE|Forarb.udført|
OMPUMPOPSTIL|REAL|Ompump/Ops|
OMPUMPFORLXB|REAL|Ompump/Forløb|
STIKSLIBANSTIL|REAL|Slib/anstil|
STIKSLIBSTK|REAL|Slib/stk|
FORHINDCUTTERANSTIL|REAL|Cutter/Anstil|
FORHINDCUTTERTIMER|REAL|Cutter/Timer|
FORHINDRODSKANSTIL|REAL|Rodsk./Anstil|
FORHINDRODSKTIMER|REAL|Rodsk./Timer|
RENSLEDSPULERANSTIL|REAL|Rens/Anstil|
STIKMXLINGTVUNDER|REAL|Stik/TV|
STIKVURDERTIMER|REAL|Vurder/timer|
STIKVURDERDATO|DATE|Vurder/Dato|
STIKMXLINGUDFXRT|DATE|Stik/Udført|
TVINSPFXRINST|STR|TV insp. før inst|
KONTROLPRODUKTSTAT|STR|Kontrol, Stat.|
KONTROLPRODUKTINITIAL|STR|Kontrol init.|
INSTALLATIONINITIAL|STR|Inst. initial|
INSTALLATIONDATO|DATE|Inst. dato|
UPONORRULLENR|STR|UPONOR rl. nr.|
UPONORPRODDATO|DATE|UPONOR dato|
INSTALLATIONADVBEBOER|ENUM|Inst.adv.beboer|0=Nej, 1=Ja
INSTALLATIONSKILTE|INT|Skilte|
INSTALLATIONBILERFLYTTET|ENUM|Biler flyttet|0=Nej, 1=Ja
INSTALLATIONDTVK|ENUM|DTVK|0=Nej, 1=Ja
INSTALLATIONPRXVEUDFØRT|ENUM|Prøvestykke|0=Nej, 1=Ja
INSTALLATIONPRXVEBRØND|STR|Prøve brønd nr.|
INSTALLATIONSTIKXBNING|STR|Inst.stik-åbning|
INSTALLATIONTVKONTROL|STR|Inst.TV-kontrol|
STIKRELINING|STR|Stikrelining|
STIKLEDNING|STR|Stikledning|
STIKDATO|DATE|Stikdato|
STIKSIGN|STR|Stiksign.|
STIKFAKTOR|REAL|Stik-Faktor før|
MXLRETNING|INT|Målretning|
STRXKNINGINIT|STR|Stræk.OK|
STRXKNINGDATO|DATE|Stræk.Dato|
INSTOMPUMPFORLXB|REAL|Ompump|
INSTSPULERTIMER|REAL|Inst.spulertimer|
STIKFAKTOREFTER|REAL|Stik-faktor efter|
STIKVURDERSPULER|REAL|Stikvurder.spuler|
MXLRETNINGFRA|STR|Målt fra|
RENOVBANKETSTK|INT|Banket stk.|
RENOVBANKETUDFXRT|DATE|Banket udført|
RENOVFXRSTERINGSTK|INT|1. ring stk.|
RENOVFXRSTERINGUDFØRT|DATE|1. ring udført|
RENOVFLGRINGESTK|INT|Flg.ring stk.|
RENOVFLGRINGEUDFXRT|DATE|Flg.ringe udført|
RENOVUDSKIFTKEGLESTK|INT|Udskift kegle stk.|
RENOVUDSKIFTKEGLEDATO|DATE|Udskift kegle dato|
RENOVKRAVUDFXRUGE|INT|Krav til uge|
RENOVKRAVUDFXRDATO|DATE|Krav til dato|
RENOVADVBEBOER|DATE|Renov.adv.beboer|
RENOVSPULERTIMER|REAL|Renov.spuler|
TXTHEDKRAV|ENUM|Krav om tæthedsprøve|0=Nej, 1=Ja
TXTHEDUDFXRTDATO|DATE|Dato tæthedsprøve|
TXTHEDUDFXRTINITIAL|STR|Init. tæthedsprøve|
DOKGODKENDTINITIAL|STR|DOK godkendt|
EFTERARBTOTALTIMER|REAL|Efterarb. total|
EFTERARBDATO|DATE|Efterarb. udført|
UPONORKONTROLDATO|DATE|UPONOR kontrol|
UPONORKONTROLINITIAL|STR|UPONOR udført af|
PRXVEEGNETPROCENT|REAL|Prøve egnet %|
PRXVEKRAVDIMGODS|REAL|Krav dim. gods|
PRXVERESULTATMIDDELGODS|REAL|Resultat middel|
PRXVERESULTATRINGSTIVHED|REAL|Resultat Ringstivhed|
PRXVERESULTATEMODUL|REAL|Resultat E-modul|
NYLEDSDR|STR|SDR|
INSTEJER|ENUM|Inst.ejer|0=Stramforing, 1=UVGlasfiber, 2=Stik, 3=TV,   4=Punktrep.,5=Brøndrenov.,6=Strømpeforing Filt, 7=Strømpeforing UV, 8=LED-UV,   9=Korthat, 10=Langhat, 11=Bolig/industri 12=Udgår, 13=Trykledning
BRXND1OMKREDS|REAL|Br.1 Omkreds|
BRXND2OMKREDS|REAL|Br.2 Omkreds|
OPMXLBESTILLING|REAL|Opm.bestil|
NYLEDOMKREDS|REAL|Ny led.omkreds|
OPMXLUDFXRT|STR|Opm.udført|
PLANLAGTDATO|DATE|Plan.dato|
TRYKPRXVEDATO|DATE|Trykprøve|
PRXVETRYKBAR|REAL|Prøvetryk bar|
PRXVETIDSEK|REAL|Prøvningstid sek|
TRYKFALDAFLXSTBAR|REAL|Trykfald aflæst bar|
PRXVEGODKENDINIT|STR|Prøve godkendt af|
PRXVEGODKENDDATO|DATE|Prøve godkendt dato|
EKSTERNLAGER|ENUM|Ekstern lager|0=Nej, 1=Ja
INSTALLATIONPRXVENUMMER|STR|Prøvenummer|
OPMXLUDFXRTDATO|DATE|Opmåldato|
FORUNDERTVINSP|REAL|Forund.TV|
FORUNDERTIMER|REAL|Forund.Timer|
DTVKINSTHL|DATE|DTVK HL|
DTVKINSTSTIK|DATE|DTVK stik|
BRXND1RENOV|ENUM|Brønd 1 renov.|0=Nej, 1=Ja
BRXND1RENOVDATO|DATE|Brønd 1 renov.dato|
BRXND1RENOVINIT|STR|Brønd 1 renov.init.|
BRXND2RENOV|ENUM|Brønd 2 renov.|0=Nej, 1=Ja
BRXND2RENOVDATO|DATE|Brønd 2 renov.dato|
BRXND2RENOVINIT|STR|Brønd 2 renov.init.|
DTVKDATO|DATE|DTVK-dato|
DTVKINIT|STR|DTVK-init.|
UVDAMP|INT|UV/Damp|
FILTINST|ENUM|Filt-inst.|0=Nej, 1=Ja
PUNKTREPARATION|ENUM|Punkt-rep.|0=Nej, 1=Ja
BRXND1EJXBNES|ENUM|Br.1 ej åbnes|0=Nej, 1=Ja
BRXND2EJXBNES|ENUM|Br.2 ej åbnes|0=Nej, 1=Ja
POSITIONTXT|STR|Position|
GODKENDPKT|DATE|Godk.pkt.|
IPONUMBER|STR|IPO-nr.|
KSDOK|ENUM|KS-Dok|0=Nej, 1=Ja
TILLADTYPE|ENUM|Tillad.type|
TILLADNUMMER|STR|Tillad.-nr.|
TILLADDATO|DATE|Tillad.dato|
KP03UDFXRT|STR|KP03-udført|
BR1DS437|ENUM|Br.1 DS437|0=Nej, 1=Ja
BR2DS437|ENUM|Br.2 DS437|0=Nej, 1=Ja
TILLADSTARTDATO|DATE|Tillad-start|
""",

    "PROJTABLE": """
NUMBER|STR|Nummer|
SEARCHNAME|STR|Søgenavn|
CREATED|DATE|Oprettet|
ACCOUNT|STR|Konto|
NAME|STR|Navn|
ADDRESS1|STR|Adresse 1|
ADDRESS2|STR|Adresse 2|
ZIPCITY|STR|Postnr/by|
COUNTRY|STR|Land/område|
ATTENTION|STR|Attention|
PHONE|STR|Telefon|
FAX|STR|Telefax|
INVOICEACCOUNT|STR|Fakturakonto|
GROUP|STR|Gruppe|
FIXEDDISCPCT|REAL|Fast rabat|
PRICEGROUP|STR|Prisgruppe|
DISCGROUP|STR|Rabatgruppe|
CASHDISC|STR|Kasserabat|
CURRENCY|STR|Valuta|
LANGUAGE_|ENUM|Sprog|0=Standard,1=Dansk,2=Engelsk,3=Tysk,4=Fransk,5=Italiensk,6=Nederlandsk,7=Islandsk
PAYMENT|STR|Betaling|
BLOCKED|ENUM|Spærret|0=Nej,1=Ja
SALESREP|STR|Sælger|
VAT|STR|Moms|
GIRONUMBER|STR|FIK/Giro|
VATNUMBER|STR|Momsnummer|
DLVADDRESS1|STR|Lev. navn|
DLVADDRESS2|STR|Lev. adr|
DLVADDRESS3|STR|Lev. adr|
DLVADDRESS4|STR|Lev. adr.|
DLVCOUNTRY|STR|Lev. land|
YOURREF|STR|Deres ref|
OURREF|STR|Vor ref|
REFERENCENUMBER|STR|Ordre|
INVENTORY|ENUM|Beholdning|0=Uændret,1=Reserver,2=Træk varer,3=Fast ordre
DELIVERYDATE|DATE|Leveres|
IMAGEFILE|STR|Billede|
DEL_USERLOCK|INT|Lås|
TAXABLE|REAL|Momsberegnes|
TAXABLE_LINEVAT|REAL|Momsberegnet|
DUTYTAXABLE|REAL|Afgift f.m.|
FEETAXABLE|REAL|Gebyr f.m.|
ROUNDOFF|REAL|Afrunding|
LINEVAT|REAL|Linjemoms|
VATAMOUNT|REAL|Momsbeløb|
DUTYTAXFREE|REAL|Afgift e.m.|
INVOICEDMST|REAL|Faktureret DKK|
INVOICEAMOUNT|REAL|Fakturatotal|
DISCOUNT|REAL|Rabat|
DEPARTMENT|STR|Afdeling|
DELIVERY|STR|Levering|
ORDERBALANCE|REAL|Varebeløb|
FEETAXFREE|REAL|Gebyr e.m.|
TRANSACTION|INT|Transaktion|
PARENTPROJNUMBER|STR|Overnummer|
PRICE|REAL|Pris|
INVOICEDCUR|REAL|Faktureret i valuta|
TOTALCOST|REAL|Omkostninger|
TOTALCOSTPLPOSTED|REAL|Driftsført|
FROMXML|ENUM|Fra XML|0=Nej,1=Ja
APPROVED|ENUM|Godkendt|0=Nej,1=Ja
INVENSTATUS|ENUM|Lagerstatus|0=Faktura,1=Følgeseddel,2=I   ordre,3=Proforma,4=Bekræftelse,5=Tilbud,6=Underordre
DOCUMENTNUMBER|STR|FakturaFølgeseddel|
DOCUMENTDATE|DATE|FakturaFølgeseddelDato|
STARTDATE|DATE|Startdato|
LISTCODE|ENUM|EU-salgs kode|0=Medtages   ikke,1=EU-handel,2=Lønforarbejdning,3=Trekant/EU-handel,4=Trekant/Lønforarb.
LINEDISC|REAL|Linjerabat|
VATBASE|REAL|Momsgrundlag|
INVOICEDONACCOUNTMST|REAL|Aconto fak. DKK|
INVOICEDONACCOUNTCUR|REAL|Aconto fak. i valuta|
TRADECODE|STR|Transaktionsart|
TRANSPORTCODE|STR|Transport|
EMAIL|STR|E-mail|
DLVEMAIL|STR|E-mail|
TOTALFIXEDDISCMST|REAL|Fast rabat DKK|
TOTALFIXEDDISCCUR|REAL|Fast rabat val|
CENTRE|STR|Bærer|
PURPOSE|STR|Formål|
DLVATTENTION|STR|Lev. Att|
DIMACCOUNTCODE|STR|Kontodim|
EANNUMBER|STR|EAN|
ORDERPHASE|ENUM|Fase|0=Oprettet,1=Tilbud,2=Aktiv,3=Afsluttet
DLVEANNUMBER|STR|Lev. EAN|
VATGROUP|STR|Momsgruppe|
OWNDUTY|REAL|Egne afgifter|
WEIGHT|REAL|Vægt|
VOLUME|REAL|Rumfang|
VATNUMBERTYPE|STR|Momsnummertype|
IGNOREINTRASTAT|ENUM|Udelad intrastat|0=Nej,1=Ja
EANLOKATION|STR|EAN lokation|
KONTAKTPERSON|STR|Fak.Attention|
DIMKONTOSTRENG|STR|DimKontoStreng|
INTERNNR|STR|InternNr|
VIDEREFAK|STR|Viderefak.|
KSOPRETTELSE|REAL|KS oprettelse|
EKSTERNLAGER|ENUM|Ekstern lager|0=Nej,1=Ja
BELXBUDLXGGER|REAL|Udlægger|
TRANSPORTBELXB|REAL|Transport|
ETPROGRAVETILLADELSE|ENUM|Gravetilladelse|0=,1=B (bygherre),2=R (rådgiver),3=H (hovedent.),4=E   (entreprenør)
ETPROLERINDHENTES|ENUM|Ler indhentes af|0=,1=B (bygherre),2=H (hovedent.),3=E (entreprenør)
ETPRORORLEVERES|ENUM|Rør leveres af|0=,1=B (bygherre),2=H (hovedent.),3=E (entreprenør)
ETPROSVEJSNINGROR|ENUM|Svejsning af rør|0=,1=B (bygherre),2=H (hovedent.),3=E (entreprenør)
ETPROSVEJSERAPPORT|ENUM|Svejserapport udf.|0=Nej,1=Ja
ETPROBOREMUDDER|ENUM|Boremudder bortskaf.|0=,1=B (bygherre),2=H (hovedent.),3=E (entreprenør)
ETPROINDMALING|ENUM|Indmåling|0=,1=B (bygherre),2=R (rådgiver),3=H (hovedent.),4=E   (entreprenør)
ETNYSTIKRENOV|ENUM|Ny stik.renov.|0=Nej,1=Ja
ETPROFAKSTATUS|ENUM|Fak.status|0=Ingen,1=Aconto,2=Oplæg,3=Slutfaktura
ETPROOPLXGDATO|DATE|Oplægsdato|
ETPROSTATUS|ENUM|Status|0=Oprettet,1=Igang,2=Hovedledn. færdig,3=Stikledn.   færdig,4=Afsluttet
ETPROUNDERGROUP|STR|Undergrp.|
EXISTBOOKEDINVOICE|ENUM|Eks.bogført faktura|0=Nej,1=Ja
EXISTREQUISITION|ENUM|Eks.rekv.|0=Nej,1=Ja
ADVBEBOER|DATE|Adv.beboer|
RXDIGHEDDATO|DATE|Rådighedsdato|
RXDIGHEDGODKENDT|ENUM|Rådighed godk.|0=Nej,1=Ja
GRAVETILLADDATO|DATE|Gravetill.dato|
GRAVETILLADNUMMER|STR|Gravetill.nr.|
GRAVETILLADGODKENDT|ENUM|Gravetill.godk.|0=Nej,1=Ja
LERNUMMER|STR|LER-nr.|
RXDIGHEDNUMMER|STR|Råd.-nr.|
LERGODKENDT|ENUM|LER-godk.|0=Nej,1=Ja
""",
}


def parse_fields():
    """Indlæs og validér alle dokumenterede felter."""

    records = []

    for table, raw_data in FIELD_DATA.items():

        table_records = []
        field_names = set()

        for line in raw_data.strip().splitlines():

            if not line.strip():
                continue

            parts = line.split("|", 3)

            if len(parts) != 4:
                raise ValueError(
                    f"Ugyldig feltlinje i {table}: {line}"
                )

            field, data_type, label, enum_text = parts

            original_field = field.strip()

            aliases = {
                ("ETPROKONTROL", "STIKMXLINGÅBNES"):
                    "STIKMXLINGXBNES",
                ("ETPROKONTROL", "INSTALLATIONPRXVEUDFØRT"):
                    "INSTALLATIONPRXVEUDFXRT",
                ("ETPROKONTROL", "INSTALLATIONPRXVEBRØND"):
                    "INSTALLATIONPRXVEBRXND",
                ("ETPROKONTROL", "RENOVFXRSTERINGUDFØRT"):
                    "RENOVFXRSTERINGUDFXRT",
                ("PROJTABLE", "NUMBER"): "NUMBER_",
                ("PROJTABLE", "GROUP"): "GROUP_",
                ("PROJTABLE", "TRANSACTION"): "TRANSACTION_",
            }

            field = aliases.get(
                (table, original_field),
                original_field,
            )

            data_type = data_type.strip()
            label = label.strip()
            enum_text = enum_text.strip()

            if not field or not label:
                raise ValueError(
                    f"Manglende feltdata: {table}.{field}"
                )

            if data_type not in TYPE_IDS:
                raise ValueError(
                    f"Ukendt datatype: {data_type}"
                )

            if field in field_names:
                raise ValueError(
                    f"Dublet: {table}.{field}"
                )

            field_names.add(field)

            table_records.append({
                "table": table,
                "field": field,
                "original_field": original_field,
                "data_type": data_type,
                "label": label,
                "enum_text": enum_text,
            })

        expected = EXPECTED_COUNTS[table]

        if len(table_records) != expected:
            raise ValueError(
                f"{table}: forventede {expected} felter, "
                f"fandt {len(table_records)}."
            )

        records.extend(table_records)

    return records


def build_definition(record):
    """Bevar kildens oplysninger og dokumentationsstatus."""

    import hashlib

    table = record["table"]
    field = record["field"]

    original_enum = record["enum_text"]
    enum_text = original_enum

    # Kildens manglende komma mellem kode 11 og 12
    # korrigeres uden at ændre kodebetydningerne.
    if table == "ETPROKONTROL" and field == "INSTEJER":
        enum_text = enum_text.replace(
            "Bolig/industri 12=",
            "Bolig/industri, 12=",
        )

    if table == "ETPROKONPOST":
        source_title = SOURCE_TITLE
    else:
        source_title = (
            f"Toms C5-feltoversigt, {table} "
            "(videresendt 2026-11-25)"
        )

    source_hash = SOURCE_HASHES.get(table)

    if source_hash is None:
        source_hash = hashlib.sha256(
            FIELD_DATA[table].strip().encode("utf-8")
        ).hexdigest()

    definition = {
        "table": table,
        "field": field,
        "data_type": record["data_type"],
        "label": record["label"],
        "enum_text": enum_text,
        "documentation_source": source_title,
        "documentation_sha256": source_hash,
        "documentation_kind": "field_dictionary",
        "note": (
            "Ledetekst fra Tom. Dokumenterer ikke "
            "arbejdsstatus eller yderligere forretningsregler."
        ),
    }

    if table not in SOURCE_HASHES:
        definition["documentation_hash_scope"] = (
            "embedded_field_transcription"
        )

    if enum_text != original_enum:
        definition["original_enum_text"] = original_enum

    if record["original_field"] != field:
        definition["original_field_name"] = (
            record["original_field"]
        )

    return definition


def read_dictionary():
    """Læs og sammenhold XALDICT med SQL-kolonner."""

    connection = connect()

    try:
        cursor = connection.cursor(as_dict=True)

        cursor.execute("""
            SELECT
                t.NAME AS TABLE_NAME,
                f.NAME AS FIELD_NAME,
                f.TYPE AS C5_TYPE
            FROM dbo.XALDICT AS t
            INNER JOIN dbo.XALDICT AS f
                ON f.FILEID = t.FILEID
            INNER JOIN INFORMATION_SCHEMA.COLUMNS AS c
                ON c.TABLE_SCHEMA = 'dbo'
                AND c.TABLE_NAME = t.NAME
                AND c.COLUMN_NAME = f.NAME
            WHERE t.FIELDID = 0
              AND f.FIELDID > 0
              AND t.NAME IN (
                  'ETPROKONPOST',
                  'ETPROKONTROL',
                  'PROJTABLE'
              )
            ORDER BY t.NAME, f.FIELDID
        """)

        result = {}

        for row in cursor.fetchall():

            key = (
                row["TABLE_NAME"].upper(),
                row["FIELD_NAME"].upper(),
            )

            result.setdefault(key, set()).add(
                row["C5_TYPE"]
            )

        cursor.close()

        return result

    finally:
        connection.close()


def main():

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Gem nye vidensposter i PostgreSQL.",
    )

    args = parser.parse_args()

    records = parse_fields()
    dictionary = read_dictionary()

    actions = []
    counts = Counter()
    enum_counts = Counter()

    print("=== TOMS C5-FELTDOKUMENTATION ===")

    print("Dokumenterede felter:", len(records))

    print(
        "Felter fundet i XALDICT og SQL:",
        len(dictionary),
    )

    print()

    with SessionLocal() as session:

        repository = KnowledgeRepository(session)
        service = KnowledgeService(session)

        source = repository.get_source(SOURCE_KEY)

        if source is None:
            raise RuntimeError(
                "C5-kilden findes ikke i KnowledgeCatalog."
            )

        for record in records:

            table = record["table"]
            field = record["field"]
            data_type = record["data_type"]

            if data_type == "ENUM":
                enum_counts[table] += 1

            key = f"{table}_{field}_field_meaning"

            definition = build_definition(record)

            description = (
                f"C5-felt {table}.{field}: "
                f"ledetekst {record['label']}; "
                f"datatype {data_type}."
            )

            observed_types = dictionary.get(
                (table.upper(), field.upper()),
                set(),
            )

            expected_type = TYPE_IDS[data_type]

            if observed_types != {expected_type}:

                print(
                    "AFVENTER XALDICT-KONTROL:",
                    f"{table}.{field}",
                    "forventet:", expected_type,
                    "fundet:", observed_types,
                )

                counts[(table, "afventer")] += 1

                continue

            if (
                data_type == "ENUM"
                and not definition["enum_text"]
            ):
                print(
                    "ENUM UDEN KODELISTE:",
                    f"{table}.{field}",
                )

            existing = repository.get_entry(
                source_id=source.id,
                knowledge_key=key,
            )

            if existing is not None:

                if existing.knowledge_type != "field_meaning":
                    raise RuntimeError(
                        f"Forkert videnskategori: {key}"
                    )

                identical = (
                    existing.description == description
                    and existing.definition == definition
                    and existing.verification_status
                    != "deprecated"
                    and existing.schema_fingerprint
                    == source.schema_fingerprint
                )

                if identical:
                    counts[(table, "uændret")] += 1
                    continue

                if (
                    existing.verification_status == "discovered"
                    and not _is_documented_field_dictionary(
                        session, existing
                    )
                    and existing.schema_fingerprint
                    == source.schema_fingerprint
                ):
                    print(
                        "REVIDERER HYPOTESE MED DOKUMENTATION:",
                        key,
                    )

                    actions.append((
                        key,
                        description,
                        definition,
                    ))

                    counts[(table, "revider")] += 1
                    continue

                print(
                    "BEVARET EKSISTERENDE POST:",
                    key,
                    existing.verification_status,
                )

                counts[(table, "bevaret")] += 1
                continue

            actions.append((
                key,
                description,
                definition,
            ))

            counts[(table, "opret")] += 1

        print("\n=== IMPORTOVERSIGT ===")

        for table in FIELD_DATA:

            print(f"\n{table}")

            print(
                "  Dokumenterede felter:",
                EXPECTED_COUNTS[table],
            )

            print(
                "  ENUM-felter:",
                enum_counts[table],
            )

            print(
                "  Nye:",
                counts[(table, "opret")],
            )

            print(
                "  Uændrede:",
                counts[(table, "uændret")],
            )

            print(
                "  Revideres:",
                counts[(table, "revider")],
            )

            print(
                "  Eksisterende bevaret:",
                counts[(table, "bevaret")],
            )

            print(
                "  Afventer kontrol:",
                counts[(table, "afventer")],
            )

        print("\nSamlet antal oprettelser og revisioner:", len(actions))

        if not args.apply:

            session.rollback()

            print(
                "\nTØRKØRSEL: Ingen ændringer gemt."
            )

            return

        try:

            for key, description, definition in actions:

                entry = service.remember(
                    source_key=SOURCE_KEY,
                    knowledge_key=key,
                    knowledge_type="field_meaning",
                    description=description,
                    definition=definition,
                    actor="tom_field_dictionary_import",
                    reason=(
                        "Import af Toms "
                        "C5-feltdokumentation"
                    ),
                )

                session.flush()

                if not _is_documented_field_dictionary(
                    session, entry
                ):
                    raise RuntimeError(
                        "Betroet dokumentationsklassificering "
                        f"afvist: {key}"
                    )

            session.commit()

        except Exception:

            session.rollback()
            raise

        print("\nIMPORT FULDFØRT.")

        print(
            "Importerede eller reviderede vidensposter:",
            len(actions),
        )


if __name__ == "__main__":
    main()
