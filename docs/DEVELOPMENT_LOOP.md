# Entwicklungs-Loop und Video-Build

Wie das Projekt gebaut wurde. Für die Nutzung der Demo ist nichts davon nötig.

## Entwicklung mit kontrolliertem Codex-Loop

Das Repository wurde entlang der in [TASKS.yaml](../TASKS.yaml) formalisierten
Phasen und des kontrollierten Loop-Modells entwickelt. Der Loop ist kein
Skript, das beliebigen Modelltext als Shell-Code ausführt. Er ist ein
begrenzter Controller für genau eine klar definierte Aufgabe pro Iteration.

Der Einstiegspunkt ist:

```bash
make loop
```

Er ruft [scripts/autonomous_build.sh](../scripts/autonomous_build.sh) und danach
[loop/controller.py](../loop/controller.py) auf. Eine Iteration führt folgenden
kontrollierten Ablauf aus:

1. Git-Repository und persistenten Loop-Zustand prüfen
2. `AGENTS.md`, `SPEC.md`, `TASKS.yaml` und das letzte Ergebnis laden
3. genau eine offene Aufgabe mit erfüllten Abhängigkeiten auswählen
4. Aufgabe, Acceptance Criteria und erlaubte Dateibereiche in einen begrenzten Prompt überführen
5. ausschließlich den fest definierten Codex-Aufruf starten
6. Quality Gates und separaten Reviewer als feste Kommandolisten ausführen
7. Ergebnis, Laufzeit, Fehler und Fortschritt atomar speichern
8. bei Fehler-, Stillstands-, Zeit- oder Security-Limits kontrolliert stoppen

Der Codex-Aufruf ist fest vorgegeben:

```bash
codex exec \
  --sandbox workspace-write \
  --ask-for-approval never \
  "<klar begrenzte Iterationsaufgabe>"
```

### Sicherheitsgrenzen des Loops

- kein `--yolo` und kein `danger-full-access`
- kein Extrahieren oder Ausführen von Shell-Code aus Modellantworten
- feste Codex-, Quality- und Review-Kommandos
- Workspace-Sandbox statt unbeschränktem Hostzugriff
- genau eine priorisierte Aufgabe pro Controller-Aufruf
- atomare Zustandsdateien für einen sicheren Wiederanlauf
- Zeit-, Iterations-, Fehler-, Stillstands- und Loggrößenlimits
- separater Review-Pass nach der Implementierung
- Abbruch bei kritischem Security-Fund

Der wiederaufnehmbare Zustand liegt unter `.loop/`:

```text
.loop/state.json
.loop/history.jsonl
.loop/current_task.json
.loop/last_result.json
.loop/blockers.json
.loop/logs/
```

Status und Wiederaufnahme:

```bash
make loop-status
make loop-resume
```

**Nachweisgrenze:** Die versionierte Historie enthält einen ausgeführten
Sicherheits-Dry-Run des Controllers. Die abgeschlossenen Entwicklungsphasen,
Tests und Reviewergebnisse sind in `TASKS.yaml` und `evidence/` dokumentiert.
Das Repository behauptet bewusst nicht, dass jede Codezeile in einer vollständig
autonomen End-to-End-Ausführung erzeugt wurde. So bleibt der Automationseinsatz
prüfbar, ohne Modellaktivität oder Messwerte zu erfinden.

Details: [docs/LOOP_ARCHITECTURE.md](LOOP_ARCHITECTURE.md).

## Autonomer Application- und Video-Build

Neben dem aufgabenbezogenen Codex-Entwicklungsloop besitzt das Repository einen
zweiten, vollständig deterministischen Master-Loop. Er prüft die echte
Anwendung, startet eine reproduzierbare Demo, nimmt definierte GUI-Zustände auf,
erzeugt deutschen Sprechertext, validiert ihn vor TTS gegen Code, Demo und
Timing, rendert das Video mit FFmpeg und prüft das Ergebnis technisch.

```bash
# Planung, Abhängigkeiten und Timeline ohne Aufnahme prüfen
./run_loop.sh --dry-run

# Vollständiger Application-/Demo-/Video-Ablauf
./run_loop.sh

# Nach Behebung eines externen Blockers ab der offenen Phase fortsetzen
./run_loop.sh --resume
```

Die Phasen reichen von `DISCOVER`, `STATIC_CHECK`, `UNIT_TEST` und
`SECURITY_CHECK` über `APPLICATION_QA`, `RECORD`,
`VERIFY_NARRATION`, `GENERATE_VOICE` und `RENDER` bis `VIDEO_QA` und
`FINAL_VERIFY`. Zustand, Retry-Zähler, Blocker und Historie werden atomar
unter `automation/state/` gespeichert. Pro Phase gelten maximal drei Versuche,
global standardmäßig 30 Iterationen und ein konfigurierbares Kommando-Timeout.

Die Video-Timeline in [video/script/timeline.json](../video/script/timeline.json)
ist die gemeinsame Source of Truth für Szenen, Dauer, deutsche Narration,
Codebelege, sichtbare Begriffe, Aufnahmeziel und Overlay. Die Aufnahme verwendet reale lokale FastAPI- und
Streamlit-Prozesse sowie allowlistete Demo-Zustände; sie führt keine
Mauskoordinaten und keinen aus Modelltext übernommenen Shell-Code aus.

Benötigte Systemwerkzeuge:

- Python 3.12 in der Projekt-Virtual-Environment
- FFmpeg und FFprobe mit H.264-, AAC-, xfade- und acrossfade-Unterstützung
- Google Chrome im Headless-Modus

OpenAI TTS ist optional. Der Schlüssel wird ausschließlich aus
`OPENAI_API_KEY` gelesen. Voice-Segmente liegen in einem persistenten,
inhaltsadressierten und nicht versionierten Cache unter `video/cache/tts/`.
Unveränderte TTS-Eingaben verursachen dadurch keine neuen API-Aufrufe; auch ein
Build ohne Schlüssel funktioniert, wenn alle benötigten Segmente validiert im
Cache vorliegen. Fehlen Cache-Einträge und der Schlüssel, meldet der Build
`READY_EXCEPT_EXTERNAL_BLOCKER` mit Exit-Code `10` und erzeugt kein
Ersatz-Audio. Eine stumme Vorschau entsteht nur nach explizitem `--skip-tts`.
Dry Run, Cache-only, Force-Modus, API-Limit und sichere Cache-Pflege sind in
[docs/TTS_CACHE.md](TTS_CACHE.md) beschrieben. Das vorgeschaltete
Narration-Gate ist in [docs/NARRATION_QA.md](NARRATION_QA.md) dokumentiert.
Untertitel werden standardmäßig nur als SRT-Sidecar erzeugt und nicht eingebrannt.

Alternative Make-Ziele:

```bash
make master-loop-dry-run
make master-loop
make master-loop-resume
make video-dry-run
make video
```

Ausführliche Architektur, Fehlerbehandlung, Exit-Codes und Artefakte:
[docs/AUTOMATION_ARCHITECTURE.md](AUTOMATION_ARCHITECTURE.md) und
[video/README.md](../video/README.md).
