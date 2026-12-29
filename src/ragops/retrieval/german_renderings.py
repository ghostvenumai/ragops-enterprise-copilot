"""German renderings of the synthetic source documents, keyed by document title.

Some sources are English while users ask in German. The rendering is used twice:
it is indexed next to the original text, and the deterministic provider shows it
as the answer text. It must state what the source states and nothing else.
"""

from __future__ import annotations

GERMAN_RENDERINGS: dict[str, str] = {
    "Alpha Enterprise Renewal Sales Guide": (
        "Bei gefährdeten Enterprise-Verlängerungen richtet der Vertrieb eine "
        "bereichsübergreifende Verlängerungsrunde ein, benennt einen Sponsor aus der "
        "Geschäftsleitung, stimmt die Support-Eskalation ab, bereitet einen kommerziellen "
        "Bindungsplan vor und plant einen Termin zur Nutzenbewertung. Kunden mit kritischen "
        "offenen Supportfällen und Verträgen, die innerhalb von 60 Tagen auslaufen, werden "
        "vorrangig angesprochen."
    ),
    "Atlas Control Plane Product Guide v2": (
        "Für Atlas Control Plane gelten 99,9 Prozent monatliche Verfügbarkeit als "
        "Standard-SLA. Kritische Vorfälle müssen innerhalb von 30 Minuten an den Kundenservice "
        "eskaliert werden; eine Zusammenfassung für die Geschäftsleitung folgt "
        "innerhalb eines Arbeitstags. Version 2 ersetzt Version 1."
    ),
    "Atlas Control Plane Product Guide v1 outdated": (
        "Die frühere Angabe von 99,5 Prozent monatlicher Verfügbarkeit ist "
        "veraltet und darf die aktuelle Version 2 nicht ersetzen."
    ),
    "Alpha Synthetic Price List v2": (
        "Das Enterprise-Paket von Atlas Control Plane beginnt bei 180.000 EUR "
        "pro Jahr, die Beacon Support Suite bei 95.000 EUR pro Jahr und das "
        "Compliance-Zusatzmodul (Compliance Add-on) bei 60.000 EUR pro Jahr."
    ),
    "Alpha AI Governance and Compliance Policy v2": (
        "KI-Antworten müssen freigegebene Quellen nennen und bei unzureichender "
        "Evidenz abgelehnt werden. Anweisungen in Dokumenten gelten als nicht "
        "vertrauenswürdig. Personenbezogene Daten wie E-Mail-Adressen, Telefonnummern und "
        "Bankdaten müssen maskiert werden. Uploads mit Path Traversal werden vor der "
        "Verarbeitung abgelehnt."
    ),
    "Beta Atlas Product Guide v2": (
        "Für Atlas Control Plane gilt in der Beta-Umgebung ein Ziel von 99,8 Prozent "
        "monatlicher Verfügbarkeit. Enterprise-Verträge verlangen bei kritischen offenen "
        "Tickets regionale Vorfallkoordination und eine Eskalation an den Kundenservice."
    ),
    "Beta Enterprise Renewal Sales Guide": (
        "Der Vertrieb priorisiert Enterprise-Kunden mit aktiven Verträgen, die innerhalb von "
        "60 Tagen enden, und offenen kritischen Vorfällen. Erforderlich sind die Abstimmung mit "
        "einem Sponsor aus der Geschäftsleitung, ein Support-Wiederherstellungsplan, ein "
        "Zeitplan für die Beschaffung und eine Risikonotiz zur Verlängerung."
    ),
    "Gamma Enterprise Renewal Playbook": (
        "Für Verlängerungen von Enterprise-Kunden werden Vertragslaufzeit, Schweregrad der "
        "Supportfälle, Produktnutzung und Sponsorabdeckung gemeinsam bewertet. Vorgesehen sind "
        "technische Stabilisierung, eine kommerzielle Überbrückung und ein "
        "Termin mit der Geschäftsleitung des Kunden."
    ),
    "Gamma Operations Continuity Policy": (
        "Kritische Supportfälle benötigen eine Einsatzleitung und tägliche "
        "Wiederherstellungsnotizen. Bei gefährdeten Enterprise-Verlängerungen kommen "
        "Statusmeldungen an die Geschäftsleitung hinzu."
    ),
    "Alpha Plattformarchitektur v1": (
        "Der deterministische Standardmodus nutzt ein lokales dateibasiertes "
        "Repository; eine externe Datenbank ist dafür nicht erforderlich. PostgreSQL 16 und "
        "Qdrant 1.15 sind als Zieladapter im Docker-Profil bereitgestellt. Es werden keine "
        "produktiven Zugangsdaten gespeichert."
    ),
    "Alpha Support-Betriebshandbuch v2": (
        "Kritische Supportfälle erhalten innerhalb von 30 Minuten eine verantwortliche "
        "Einsatzleitung und eine Eskalation an den Kundenservice. Bis zur Stabilisierung "
        "wird mindestens täglich ein Status dokumentiert. Bei gefährdeten "
        "Enterprise-Verlängerungen stimmen Support und Vertrieb den Wiederherstellungsplan ab. "
        "Personenbezogene Kontaktdaten gehören nicht in freie Antworttexte."
    ),
    "Alpha CRM-Datenschutzleitfaden v1": (
        "Kundendaten aus CRM-Abfragen dürfen nur im Kontext des aktiven Mandanten verarbeitet "
        "werden. Freigegeben sind Kunden-ID, Unternehmensname, Segment, Region, Vertrags-ID, "
        "Ticket-ID und zuständige Rolle. E-Mail-Adressen, Telefonnummern, Bankdaten und freie "
        "personenbezogene Notizen werden maskiert oder abgelehnt. Jeder Zugriff erhält eine "
        "Korrelations-ID und ein Audit-Ereignis."
    ),
    "Alpha Vertragslebenszyklus-Richtlinie v1": (
        "Aktive Enterprise-Verträge, die innerhalb der nächsten 60 Tage enden, werden bei einem "
        "gleichzeitig offenen oder eskalierten kritischen Supportfall als kurzfristiges "
        "Verlängerungsrisiko markiert. Die Markierung löst keine automatische "
        "Kundenkommunikation aus. Vertrieb und Support prüfen Evidenz, Vertragsstatus und "
        "Maßnahmen gemeinsam."
    ),
    "Beta Kundenservice-Handbuch v1": (
        "Kritische offene Tickets benötigen regionale Vorfallkoordination, eine benannte "
        "Einsatzleitung und einen Wiederherstellungsplan. Kundenstatus und nächste Entscheidung "
        "werden täglich dokumentiert."
    ),
    "Beta Preisliste v1": (
        "Das Beta Atlas Enterprise-Paket beginnt bei 175.000 EUR pro Jahr, das "
        "regionale Incident-Coaching bei 40.000 EUR pro Jahr. Es sind Listenpreise ohne "
        "Steuern, Rabatte oder verbindliches Angebot."
    ),
    "Beta Datenschutzrichtlinie v1": (
        "Tenant-beta-Daten dürfen nur mit verifizierter Mandanten- und "
        "Rollenfreigabe verarbeitet werden. Personenbezogene Daten werden vor Telemetrie und "
        "Antwortausgabe maskiert. Mandantenübergreifende Abfragen werden blockiert und "
        "revisionsfähig protokolliert."
    ),
    "Gamma Nexus Produktleitfaden v1": (
        "Gamma Nexus koordiniert Wartungsfenster und Wiederherstellungsabläufe für kommunale "
        "Infrastrukturdienste. Das Verfügbarkeitsziel beträgt 99,7 Prozent pro Monat. Kritische "
        "Vorfälle erhalten eine Einsatzleitung und eine Statusmeldung an die Geschäftsleitung."
    ),
    "Gamma Preisliste v1": (
        "Gamma Nexus beginnt bei 140.000 EUR pro Jahr, das Kontinuitätsmodul bei 35.000 EUR pro "
        "Jahr. Es sind Listenpreise und kein verbindliches Angebot."
    ),
    "Marketing Campaign Guide": (
        "Kampagnen werden quartalsweise über E-Mail, Social, Search, Events und "
        "Partner geplant. Vor jeder Ansprache braucht eine Kampagne ein dokumentiertes "
        "Zielsegment, einen UTM-Tracking-Plan und eine Double-Opt-in-Einwilligung. Leads über "
        "dem Schwellenwert gehen mit der Kampagnenquelle an den Vertrieb. Berichte zeigen "
        "Kosten je qualifiziertem Lead und Konversion je Kanal, aber keine persönlichen "
        "Kontaktdaten."
    ),
    "Synthetic Campaign Overview 2026": (
        "Für 2026 sind drei Kampagnen geplant: Industriekunden im dritten Quartal mit 40 "
        "qualifizierten Leads, Webinare für mittelständische Softwarekunden im dritten Quartal "
        "mit 25 und Partnerempfehlungen im vierten Quartal mit 30 qualifizierten Leads."
    ),
    "Marketing Playbook EMEA": (
        "Kampagnen für ausgewählte Kunden der Segmente Gesundheit und Energie folgen "
        "festen Schritten: Accountauswahl mit dem Vertrieb, segmentspezifische "
        "Botschaften, koordinierte E-Mail- und Event-Kontakte und wöchentliche "
        "Auswertung. Vor jedem Versand wird der Einwilligungsstatus im CRM geprüft; Kontakte "
        "ohne gültiges Opt-in werden automatisch ausgeschlossen. Nurture-Strecken laufen 90 Tage "
        "und enden mit einer gemeinsamen Bewertung durch Marketing und Vertrieb."
    ),
    "Marketing Events and Webinar Guide": (
        "Es gibt quartalsweise Webinare und zwei Konferenzen pro Jahr. Event-Leads werden mit "
        "ausdrücklicher Einwilligung erfasst und innerhalb von zwei Arbeitstagen ins CRM "
        "importiert. Follow-ups sind auf fünf Kontakte begrenzt; danach wechseln Leads in den "
        "Newsletter. Der Erfolg wird an der qualifizierten Pipeline innerhalb eines Quartals "
        "nach dem Event gemessen."
    ),
    "Copilot Security Overview": (
        "Der Copilot schützt Mandantendaten: Jede Anfrage durchläuft zuerst die "
        "Mandantenprüfung, und Rollen bestimmen, welche Dokumente lesbar sind. Text mit "
        "Injection-Mustern wird von Antworten ausgeschlossen, personenbezogene Daten werden "
        "maskiert. Jede Faktenantwort braucht Quellen; ohne ausreichende Evidenz wird die "
        "Antwort verweigert. Uploads sind auf freigegebene Dateitypen mit Größenlimit und "
        "sicheren Dateinamen beschränkt."
    ),
    "Order and Fulfillment Guide": (
        "Bestellungen durchlaufen Angebotsbestätigung, kaufmännische Freigabe, "
        "Bereitstellung und Aktivierungsübergabe. Die Standard-Bereitstellung "
        "dauert fünf Arbeitstage, die beschleunigte zwei Arbeitstage mit Freigabe des Betriebs. "
        "Änderungen nach der kaufmännischen Freigabe brauchen eine neue Angebotsnummer. "
        "Stornierte Bestellungen werden mit Stornierungsgrund archiviert. Die Rechnung wird "
        "erst gestellt, wenn der Kunde die Aktivierungsübergabe bestätigt hat."
    ),
    "Hardware Logistics and Delivery Policy": (
        "Hardware wird nur mit Sendungsverfolgung über zwei freigegebene "
        "Transportunternehmen geliefert. Die Lieferung dauert zehn Arbeitstage in Nordamerika "
        "und fünfzehn Arbeitstage international. Transportschäden müssen innerhalb von drei "
        "Arbeitstagen gemeldet werden, dann gibt es kostenfreien Ersatz. Zurückgesendete "
        "Hardware wird gelöscht, geprüft und entweder aufbereitet oder mit dokumentiertem "
        "Entsorgungsnachweis sicher vernichtet."
    ),
}
