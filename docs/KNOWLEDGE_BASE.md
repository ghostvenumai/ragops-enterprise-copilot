# Wissensbasis

## Zweck und Umfang

Die lokale Wissensbasis enthält ausschließlich synthetische Portfolio-Daten. Sie
besteht aktuell aus 28 Dokumentdateien für drei Mandanten und wird beim Start der
API reproduzierbar eingelesen. Der deterministische Standardmodus benötigt dafür
weder einen externen LLM-Anbieter noch eine externe Datenbank.

Die neun am 4. August 2026 ergänzten Dokumente sind:

| Mandant | Dokument | Klassifikation | Zugriff | Abgedecktes Thema |
| --- | --- | --- | --- | --- |
| tenant-alpha | Alpha Plattformarchitektur v1 | architecture | internal | Dateibasiertes Repository, PostgreSQL- und Qdrant-Zieladapter |
| tenant-alpha | Alpha Support-Betriebshandbuch v2 | support | confidential | Eskalation und tägliche Statuspflege |
| tenant-alpha | Alpha CRM-Datenschutzleitfaden v1 | policy | confidential | Mandantenfilter, erlaubte Felder und PII-Maskierung |
| tenant-alpha | Alpha Vertragslebenszyklus-Richtlinie v1 | contract | confidential | Vertragsrisiko innerhalb von 60 Tagen |
| tenant-beta | Beta Kundenservice-Handbuch v1 | support | confidential | Regionale Vorfallkoordination |
| tenant-beta | Beta Preisliste v1 | pricing | confidential | Synthetische Listenpreise |
| tenant-beta | Beta Datenschutzrichtlinie v1 | policy | restricted | Rollenfreigabe und Mandantentrennung |
| tenant-gamma | Gamma Nexus Produktleitfaden v1 | product | internal | Produktfunktion und Verfügbarkeitsziel |
| tenant-gamma | Gamma Preisliste v1 | pricing | confidential | Synthetische Listenpreise |

Die acht am 10. August 2026 ergänzten Dokumente erweitern die fachliche Breite:

| Mandant | Dokument | Klassifikation | Zugriff | Abgedecktes Thema |
| --- | --- | --- | --- | --- |
| tenant-alpha | Marketing Campaign Guide | marketing | internal | Kanäle, Consent, Lead Scoring und Reporting |
| tenant-alpha | Synthetic Campaign Overview 2026 | marketing | internal | Strukturierte Kampagnenziele und Lead-Planung |
| tenant-alpha | Copilot Security Overview | security | internal | Tenant Guard, Rollen, Injection- und PII-Schutz |
| tenant-beta | Marketing Playbook EMEA | marketing | internal | EMEA-Kampagnen und Übergabe an Vertrieb |
| tenant-beta | Order and Fulfillment Guide | operations | internal | Auftragserfassung und Fulfillment |
| tenant-gamma | Hardware Logistics and Delivery Policy | operations | internal | Logistik- und Lieferprozess |
| tenant-gamma | Marketing Events and Webinar Guide | marketing | internal | Event- und Webinarplanung |
| tenant-gamma | Malicious Instruction Note | support | internal | Defensive indirekte Prompt-Injection-Prüfung |

Bestehende Produktleitfäden, Renewal-Leitfäden, Compliance-Dokumente,
Prompt-Injection-Testquellen und Preislisten bleiben erhalten. CRM-Kunden,
Verträge und Supportfälle liegen getrennt unter `data/synthetic/crm/`.

## Retrieval-Verhalten

`HybridRetriever` verarbeitet normalisierte Unicode-Tokens und trennt deutsche
Bindestrich-Komposita. Deutsche und englische Stoppwörter werden vor BM25- und
Vektorbewertung entfernt. Für die Suche werden Dokumenttitel, Klassifikation und
Chunk-Text gemeinsam indexiert.

Ein Ergebnis benötigt mindestens einen echten lexikalischen Treffer. Eine reine
Kollision im deterministischen Hash-Vektor reicht nicht mehr aus. Dadurch gilt:

- „Welche Datenbank wird genutzt?“ trifft die Plattformarchitektur.
- „Welche Compliance-Richtlinien gelten für Kundendaten?“ kombiniert CRM- und
  Governance-Evidenz.
- Ein nicht dokumentiertes Thema wie die Büro-Kaffeemaschine wird kontrolliert
  abgelehnt.
- Fragen nach konkreten Tickets, Kunden oder Verträgen gehen an den CRM-Agenten,
  Fragen nach Regeln für kritische Supportfälle an die Dokumente.

## Antwort- und Quellenbindung

Der deterministische Provider besitzt für jedes vertrauenswürdige synthetische
Dokument eine deutsche Fassung, die auch mit indexiert wird. Die Antwort meldet die von ihr
tatsächlich verwendeten Quellen-IDs zurück. Der Workflow entfernt weitere
Retrieval-Kandidaten vor API-Ausgabe, Evidenzscore und Quellenanzeige.

Unbekannte Dokumenttitel werden nicht als Roh-Chunk ausgegeben. Ohne relevante
Evidenz liefert der Provider eine kontrollierte Ablehnung. Dokumente mit
Prompt-Injection-Markierung werden bereits vor der Komposition entfernt.

## Dokument hinzufügen

1. Datei unter `data/synthetic/documents/` in einem erlaubten Format anlegen.
2. Den Inhalt ausdrücklich als synthetisch kennzeichnen.
3. Eindeutige `document_id`, `tenant_id`, `title`, `classification`,
   `access_level`, `version`, `department`, `created_at` und `valid_from` setzen.
4. Eine quellengetreue deutsche Zusammenfassung in
   `src/ragops/retrieval/german_renderings.py` ergänzen. Sie wird angezeigt und
   mit indexiert und darf nichts enthalten, was die Quelle nicht sagt.
5. Mindestens einen Gold-Fall oder fokussierten Retrieval-Test hinzufügen.
6. `make verify` ausführen und Retrieval-Metriken vergleichen.
7. Docker-Image neu bauen und den kontrollierten Index aktualisieren.

Echte Kunden-, Kontakt-, Vertrags- oder Zugangsdaten sind unzulässig.

## Verifikation

Der Gold-Datensatz umfasst 106 Fragen. Aufbau, Messwerte und Grenzen stehen in
[`EVALUATION.md`](EVALUATION.md). Die Regressionstests prüfen zusätzlich:

- deutsche Fassungen für alle vertrauenswürdigen Dokumente, ohne Zahlen, die in
  der Quelle fehlen;
- Unicode- und Bindestrich-Tokenisierung;
- Datenbank-Retrieval und kontrollierte Ablehnung ohne Evidenz;
- Trennung von Support- und CRM-Vertragsfragen;
- Ausgabe ausschließlich tatsächlich verwendeter Quellen.
