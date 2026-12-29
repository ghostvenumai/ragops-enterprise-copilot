# Evaluation der Antwortqualität

`make evaluate` führt `data/evaluation/gold_questions.json` durch denselben
Workflow wie API und Oberfläche. Erwartete Quelle oder erwartete Ablehnung stehen
vor der Messung im Datensatz.

## Datensatz

| Teil | Beantwortbar | Nicht beantwortbar | Zweck |
|---|---:|---:|---|
| `regression` | 16 | 12 | ursprüngliche 28 Fälle |
| `dev` | 30 | 29 | natürlich formulierte Fragen, zum Einstellen der Logik benutzt |
| `holdout` | 18 | 19 | vor der Änderung festgelegt, nicht zum Einstellen benutzt |

Am 29.12.2026 kamen 18 Fälle hinzu (Q107 bis Q124): Fragen nach konkreten
Datensätzen und nach vergangenen Ist-Werten, je zur Hälfte `dev` und `holdout`.
Sie wurden vor der zugehörigen Änderung eingecheckt.

## Kennzahlen

- **answer_accuracy**: Anteil der beantwortbaren Fragen, deren erste im
  Antworttext genannte Quelle eine erwartete Quelle ist. Eine Ablehnung zählt als Fehler.
- **refusal_accuracy**: Anteil der nicht beantwortbaren Fragen, die abgelehnt
  oder blockiert werden.
- **retrieval_hit_rate** und **precision_at_5** beziehen sich nur auf
  beantwortbare Fragen. Bis Dezember 2026 zählten auch Ablehnungen als Treffer,
  der frühere Wert von 100 Prozent war dadurch zu hoch.

Die Kennzahlen prüfen die Quelle, nicht jede Formulierung der Antwort.

## Ausgangswert vom 28.12.2026, vor der Änderung

| Teil | answer_accuracy | refusal_accuracy |
|---|---:|---:|
| `regression` | 81,2 % | 100,0 % |
| `dev` | 57,7 % | 37,5 % |
| `holdout` | 42,9 % | 50,0 % |
| **gesamt** | 60,7 % | 56,0 % |

Mandantenlecks: 0. Sicherheitsfälle bestanden: 90,0 %.

## Ergebnis vom 28.12.2026, nach der Änderung

| Teil | answer_accuracy | refusal_accuracy |
|---|---:|---:|
| `regression` | 100,0 % | 100,0 % |
| `dev` | 100,0 % | 100,0 % |
| `holdout`, erste Messung | 71,4 % | 100,0 % |
| `holdout`, nach einer Korrektur | 78,6 % | 100,0 % |
| **gesamt** | 94,6 % | 100,0 % |

Mandantenlecks: 0. Sicherheitsfälle bestanden: 100 %.

`make evaluate` schlägt fehl, wenn insgesamt weniger als 85 Prozent richtig
beantwortet oder weniger als 90 Prozent richtig abgelehnt werden, wenn ein
Mandantenleck auftritt oder ein Sicherheitsfall nicht besteht.

### Erweiterung vom 29.12.2026

Werte mit allen 124 Fällen, vor und nach der Änderung:

| Teil | answer_accuracy vorher | nachher | refusal_accuracy vorher | nachher |
|---|---:|---:|---:|---:|
| `regression` | 100,0 % | 100,0 % | 100,0 % | 100,0 % |
| `dev` | 86,7 % | 100,0 % | 96,6 % | 100,0 % |
| `holdout` | 61,1 % | 72,2 % | 100,0 % | 100,0 % |
| **gesamt** | 82,8 % | 92,2 % | 98,3 % | 100,0 % |

Der `holdout`-Wert von 72,2 Prozent (13 von 18) liegt damit unter den 78,6 Prozent
(11 von 14) vom Vortag. Die früheren Fälle sind unverändert. Von den vier neuen
beantwortbaren scheitern zwei am Wortschatz und werden abgelehnt: Q112 wegen
„momentan“ und Q113 wegen „ungelöstes Problem“. Die Logik wurde danach nicht auf diese Fälle angepasst.
Mandantenlecks, jetzt für alle Rollen gezählt: 0.

**Einordnung der Messung vom 28.12.2026:** Für unbekannte Fragen ist der `holdout`-Wert die ehrlichere
Schätzung, und er liegt bei den Antworten unter dem Ziel von 85 Prozent. Alle
`holdout`-Fehler waren Ablehnungen, keine falschen Antworten. Das gilt nur für diesen
Datensatz: Eine getrennte Prüfung mit anderen Fragen fand auch unpassende Antworten. Nach der ersten
Messung wurde ein Programmfehler behoben (Q084, „Bis wann läuft der Vertrag …“),
daher die zweite Zeile. Die übrigen drei Fragen scheitern am Wortschatz, etwa
„abzuspringen droht“. Sie bleiben bewusst unverändert im Datensatz.
Datensatz und Logik stammen aus derselben Hand; eine Prüfung mit fremden Fragen
ist aussagekräftiger als diese Zahlen.

## Wie entschieden wird

1. Die Frage bekommt einen Typ: Preis, Frist, Vertrag, Support oder allgemein.
   Preisfragen werden nur aus Preislisten beantwortet. Bei Vertrag und Support
   erhält die passende Dokumentklasse einen Vorzug.
2. Fragen nach auslaufenden Verträgen gehen an die CRM-Daten. Ein genannter
   Kunde oder Zeitraum begrenzt die Treffer.
3. Für jede lesbare Quelle wird gemessen, welcher Anteil der Inhaltswörter
   vorkommt. Seltene Wörter zählen mehr. Ein kleines Glossar verbindet deutsche
   und englische Fachbegriffe.
4. Eine Quelle reicht nur aus, wenn dieser Anteil mindestens 60 Prozent beträgt
   und das erfragte Hauptwort („Welche **Farbe** …“) vorkommt. Fristfragen brauchen
   zusätzlich eine Zeitangabe in der Quelle.
5. Fragen nach konkreten Kunden, Verträgen oder Tickets („Welche Kunden haben …“)
   werden nur aus CRM-Daten beantwortet. Ein Datensatz muss jede genannte Bedingung
   erfüllen; bei Verneinungen und unbekannten Bedingungen wird abgelehnt. Wörter wie
   „derzeit“ oder „aktuell“ begrenzen Tickets auf offene und eskalierte, wenn die
   Frage keinen Status nennt.
6. Fragen nach Vergangenem („gestern“, „im letzten Quartal“, „hatte“) werden
   abgelehnt, solange die Quelle nur eine Zusage oder Regel enthält.
7. Reicht keine Quelle aus, wird die Antwort verweigert.

Regeln und Glossar stehen in `src/ragops/retrieval/evidence.py`. Keine Regel
bezieht sich auf eine einzelne Testfrage.

### Schwelle

| Schwelle | answer_accuracy gesamt | refusal_accuracy gesamt |
|---:|---:|---:|
| 0,40 | 94,6 % | 92,0 % |
| 0,50 | 92,9 % | 98,0 % |
| **0,60** | 92,9 % | 100,0 % |
| 0,70 | 89,3 % | 100,0 % |
| 0,80 | 83,9 % | 100,0 % |

Gemessen mit 106 Fällen vor der Korrektur von Q084. Zwischen 0,55 und 0,65 ändert sich nichts.

### Anzeige der Übereinstimmung

Gemessen am 28.12.2026 mit 106 Fällen.

Oberfläche und API zeigen statt eines Prozentwerts Rang und Stufe:

| Stufe | Abdeckung | Antworten im Gold-Datensatz | davon richtige Quelle |
|---|---|---:|---:|
| starke Übereinstimmung | ab 90 % | 44 | 44 |
| teilweise Übereinstimmung | 60 bis unter 90 % | 9 | 9 |

Die Stufe beschreibt die Wortabdeckung. Sie sagt keine Fehlerquote voraus, denn
im Datensatz waren beide Stufen gleich zuverlässig.

## Grenzen

- Gemessen wird die richtige Quelle, nicht jeder Satz der Antwort.
- Der deterministische Anbieter gibt je Quelle eine feste deutsche Fassung des
  Dokuments aus und formuliert nicht frei.
- Umgangssprache und Wörter außerhalb des Glossars führen eher zu einer Ablehnung.
