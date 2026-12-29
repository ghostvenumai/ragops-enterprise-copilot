"""Deterministic check whether a source actually covers a question.

The retriever ranks sources; this module decides whether the best one is good
enough to answer. The rules are general: question types, a small German/English
domain glossary, and the share of the question's content words found in a source.
No rule refers to an individual question.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache

from ragops.ingestion.normalization import normalize_text, tokenize

# Share of the weighted content words a source must cover, see docs/EVALUATION.md.
MINIMUM_COVERAGE = 0.6
STRONG_COVERAGE = 0.9


class QuestionType(StrEnum):
    PRICE = "price"
    DEADLINE = "deadline"
    CONTRACT = "contract"
    SUPPORT = "support"
    GENERAL = "general"


PREFERRED_CLASSES: dict[QuestionType, frozenset[str]] = {
    QuestionType.PRICE: frozenset({"pricing"}),
    QuestionType.CONTRACT: frozenset({"contract", "sales"}),
    QuestionType.SUPPORT: frozenset({"support"}),
}

# Concept -> word beginnings (German, folded umlauts, and English).
_GLOSSARY: dict[str, tuple[str, ...]] = {
    "price": (
        "kostet",
        "kosten",
        "cost",
        "preis",
        "teuer",
        "teurer",
        "price",
        "pricing",
        "gebuehr",
        "bezahl",
        "eur",
    ),
    "availability": ("verfuegbar", "availab", "sla", "uptime", "zuverlaessig"),
    "critical": ("kritisch", "critical"),
    "incident": ("ticket", "vorfall", "vorfaell", "stoerung", "incident", "case", "fall", "faell"),
    "support": ("support", "kundenservice", "kundendienst"),
    "escalation": ("eskal", "escalat"),
    "contract": ("vertrag", "vertraeg", "contract"),
    "renewal": ("verlaenger", "renewal"),
    "expiry": (
        *("laeuft", "laufen", "laufzeit", "auslauf", "auslaeuf", "ablauf", "ablaeuf"),
        *("enden", "endet", "expir", "ending"),
    ),
    "risk": ("risik", "risk", "gefaehrd"),
    "customer": ("kunde", "customer"),
    "order": ("bestell", "order", "auftrag"),
    "provisioning": ("bereitstell", "provision"),
    "invoice": ("rechnung", "invoic", "abrechn"),
    "cancellation": ("stornier", "storno", "cancel"),
    "delivery": ("liefer", "deliver", "versand", "versend", "sendung", "shipp", "shipm", "ships"),
    "damage": ("schaden", "schaed", "beschaedig", "kaputt", "defekt", "damage"),
    "return": ("rueckgabe", "ruecksend", "zurueckge", "retour", "returned"),
    "report": ("meld", "gemeldet", "report", "bericht"),
    "event": ("event", "veranstaltung"),
    "campaign": ("kampagne", "campaign"),
    "consent": ("einwillig", "zustimm", "consent", "opt"),
    "contact": ("kontakt", "contact", "anschreib", "ansprech", "ansprach", "outreach", "empfaeng"),
    "personal_data": ("personenbezogen", "persoenlich", "personal", "pii"),
    "phone": ("telefon", "phone"),
    "protection": ("schutz", "schuetz", "geschuetz", "protect", "maskier", "mask"),
    "upload": ("upload", "hochlad", "hochgelad"),
    "file": ("datei", "file"),
    "database": ("datenbank", "database", "datenspeicher", "persistenz"),
    "compliance": ("compliance", "datenschutz", "privacy", "dsgvo", "gdpr", "governance"),
    "credentials": ("passwo", "kennwo", "zugangsdaten", "credential"),
    "segment": ("zielgruppe", "segment"),
    "change": ("aender", "change"),
    "priority": ("zuerst", "vorrang", "priorit", "prioris", "prioriti"),
    "north_america": ("nordamerika", "usa", "kanada"),
    "lead_role": ("einsatzleit", "commander", "leitung"),
    "executive": ("geschaeftsleit", "executive"),
    "action": ("massnahm", "action", "schritt", "step"),
    "answer": ("antwort", "answer"),
    "request": ("anfrag", "abfrag", "request", "quer"),
    "approval": ("genehmig", "freigab", "freigegeb", "approv"),
    "audit": ("protokoll", "audit"),
    "hardware": ("hardware", "geraet"),
    "output": ("ausgab", "ausgegeb", "ausgeb", "output"),
    "activation": ("aktivier", "activat"),
    "source": ("quelle", "source", "citation"),
    "documented": ("dokumentier", "documented"),
    "insufficient": ("fehlend", "unzureichend", "insufficient"),
    "outdated": ("veraltet", "outdated", "frueher", "alte", "alten"),
    "maintenance": ("wartung", "maintenance"),
    "partner": ("partner",),
    "deadline": ("zeit", "frist", "reaktionszeit", "dauer", "deadline"),
}

# Function words, auxiliaries and verbs that carry no subject matter.
_STOPWORDS = frozenset(
    """
    a an and are as at by for from how in is it of on or the to what when which who with does do
    aber ab alle allem allen aller alles als also am an auch auf aus bei beim bis da dabei damit
    dann das dass dem den denn der des deren dessen die dies diese diesem diesen dieser dieses
    doch dort du durch ein eine einem einen einer eines er es etwa euch euer fuer ganz gegen
    gerade her hier hin ich ihr ihre ihrem ihren ihrer im in ins ja je jede jedem jeden jeder
    jedes jemand kein keine keinen man mal mein meine mich mir mit nach nicht noch nun nur ob
    oder ohne sehr sein seine sich sie so sobald sowie statt ueber um und uns unser unsere
    unserem unseren unserer unter vom von vor waehrend weil wenn wieder wir zu zum zur zwischen
    wann warum was welche welchem welchen welcher welches wem wen wer weshalb wie wieso wo wofuer
    womit wodurch woran worauf wovon woher wohin
    bin bist ist sind war waren wird werden wurde wurden worden hat habe haben hatte hatten
    kann koennen koennte darf duerfen muss muessen soll sollen sollte sollten will wollen
    wuerde wuerden mag moechte moechten
    bitte danke hallo gern gerne genau aktuell aktuelle aktuellen aktueller derzeit derzeitig
    eigentlich ungefaehr insgesamt jetzt heute konkret konkrete konkreten bestimmte bestimmten
    gibt geben gilt gelten gelte geltend steht stehen liegt liegen lautet lauten nennt nennen
    nenne sag sage sagen sagt zeig zeige zeigen erklaer erklaere erklaeren beschreib beschreibe
    passiert passieren geschieht geschehen macht machen tun tut getan bekommt bekommen erhaelt
    erhalten braucht brauchen brauche benoetigt benoetigen verwendet verwenden nutzt nutzen
    genutzt rechne rechnen erfuellen erfuellt beachten beachtet stellen gestellt findet finden
    statt umfasst umfassen enthaelt enthalten vorgesehen sieht zugesagt zugesagte zugesagten
    geht gehen gehst umgehen nenn schreib schreibe schreiben system
    liste aufliste auflisten
    mache achten achte bekomme bekam komme kommt kommen kam gegeben gueltig gueltige reagieren
    reagiert immer
    hoch hohe hohen lange lang laenge schnell oft haeufig viel viele vielen start beginn
    gleichzeitig naechste naechsten mindestens maximal
    innerhalb per relevant massgeblich verlangt verlangen
    """.split()
)

# Words that frame a question but say little about its subject.
_WEAK_TERMS = frozenset(
    {"jahr", "jaehrlich", "monat", "monatlich", "tag", "tage", "tagen", "regel", "richtlini"}
    | {"polic", "standard", "enterpris", "paket", "produkt", "version", "guid", "handbuch"}
    | {"packag", "betrieb"}
)
_WEAK_CONCEPTS = frozenset({"action"})
_WEAK_WEIGHT = 0.3
_PARTIAL_MATCH = 0.4
_SUBWORD_MATCH = 0.7
# German capitalizes nouns: lowercase verbs and adjectives say less about the subject.
_NON_NOUN_WEIGHT = 0.5

_DEADLINE_QUESTION = re.compile(
    r"\b(wie (lange|schnell|oft|haeufig)|(bis|ab) wann|wie viel zeit|how (long|fast|often))\b"
)
_TIME_EXPRESSION = re.compile(
    r"minut|stunde|\btage?n?\b|arbeitstag|taeglich|woechentlich|monat|quartal|\bjahr"
    r"|\bdays?\b|\bhours?\b|daily|weekly|quarterly"
    r"|\berst\b|\bonly after\b"
)
_OBLIGATION = re.compile(
    r"\b(muss|muessen|darf|duerfen|braucht|brauchen|erforderlich|voraussetzung\w*|pflicht\w*"
    r"|must|requires?|required)\b"
)
_PRICE_QUESTION = re.compile(
    r"\bwie ?viel (kostet|kosten|zahlt|zahlen|bezahl|verlang)|\bwas (zahlt|zahlen)"
)
# "Which customers ...", "list the tickets", "are there tickets ...": asks for records.
_RECORD_REQUEST = re.compile(
    r"\b(?:welche[mnrs]?|wie viele|which|how many|zeig\w*|liste\w*|list|show|nenne?"
    r"|gib|gibt es|haben wir|wer hat|who has|are there)\b((?: [a-z0-9]+)+)"
)
_RECORD_CONCEPTS = frozenset({"customer", "contract", "incident"})
_RECORD_STATES = frozenset({"critical", "escalation"})
_RECORD_STATE_WORDS = re.compile(
    r"(offen|geschlossen|laufend|aktiv|bestehend|open|closed|active)\w*"
)
_CONTRACT_END = re.compile(r"\bwann\b.*\b(laeuft|laufen|endet|enden)\b")
# Rules and definitions, in contrast to the current state of individual records.
_DEFINITION = re.compile(
    r"\b(?:gilt|gelten) als\b|\b(?:muss|muessen|darf|duerfen|soll\w*)\b.*\bwerden\b"
)
_ADVICE = re.compile(r"\b(soll\w*|zu tun|should)\b")
_CLAUSE_END = re.compile(r"[?!]+|\.(?=\s|$)|,? und (?=(?:was|wie|wer|welche\w*)\b)", re.I)
_NEGATION = re.compile(r"\b(kein\w*|nicht|ohne|nie|niemals|ausser|no|not|without)\b")
# "gestern", "im letzten Monat": asks for something that has already happened.
_TIME_UNIT = (
    r"(?:tag\w*|woche\w*|monat\w*|quartal\w*|jahr\w*|days?|weeks?|months?|quarters?|years?)"
)
_PAST_TIME = re.compile(
    r"\b(?:gestern|vorgestern|gestrig\w*|damals|bisher|yesterday"
    rf"|(?:letzt|vergangen|vorig|vorherig)\w*(?: \w+)? {_TIME_UNIT}|last {_TIME_UNIT})\b"
)
_PAST_TENSE = re.compile(
    r"\b(?:war|waren|hatte|hatten|wurde|wurden|gab|betrug|lag|lief|kostete|kosteten|dauerte"
    r"|dauerten|brauchte|brauchten|erreichte|erreichten|were|did|had)\b"
)
# "hat ... gedauert": lowercase participle at the end, so that nouns do not match.
_PERFECT = re.compile(
    r"\b(?:[Hh]at|[Hh]aben)\b.*\b(?:[a-zäöü]{2,5})?"
    r"(?:ge[a-zäöüß]{2,}(?:t|en)|erreicht|erzielt|verursacht|verkauft)\s*[?.!]?\s*$"
)
# Present-time words among the stopwords: "derzeit" asks for what is still open.
_PRESENT_TIME = re.compile(r"\b(?:gerade|aktuell(?:e|en|er)?|derzeit(?:ig)?|jetzt|heute|nun)\b")
_COMMITMENT = re.compile(
    r"\b(?:zugesagt|zugesichert|vereinbart|festgelegt|versprochen|garantiert|geplant"
    r"|vorgesehen|agreed|promised|planned)\w*"
)
# "Welche Farbe ...", "Wie viele Server ...", "Wie alt ...": the word asked for.
_FOCUS = re.compile(r"\b(?:welche[mnrs]?|wie viele|which|how many)\b((?: [a-z0-9]+)+)")
_FOCUS_ADJECTIVE = re.compile(r"\bwie ([a-z]+) (?:ist|sind|war|waren)\b")
_SUFFIXES = ("ungen", "ung", "eten", "ete", "et", "ern", "t", "en", "em", "er", "es", "e", "n", "s")


def fold(text: str) -> str:
    lowered = normalize_text(text).lower()
    for source, target in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        lowered = lowered.replace(source, target)
    return lowered


def stem(token: str) -> str:
    """Strip up to two endings and plural umlauts; applied to questions and sources alike."""
    for _ in range(2):
        for suffix in _SUFFIXES:
            if token.endswith(suffix) and len(token) - len(suffix) >= 4:
                token = token[: -len(suffix)]
                break
    for umlaut, vowel in (("ae", "a"), ("oe", "o"), ("ue", "u")):
        token = token.replace(umlaut, vowel)
    return token


_SEGMENT = stem("enterprise")


def _concept(token: str) -> str | None:
    for concept, beginnings in _GLOSSARY.items():
        if any(
            token == beginning or (len(beginning) > 3 and token.startswith(beginning))
            for beginning in beginnings
        ):
            return concept
    return None


def _term(token: str) -> str:
    return _concept(token) or stem(token)


def _compound_parts(token: str) -> tuple[str, str] | None:
    """Split a German compound such as 'transportschaden' at a glossary word."""
    own = _concept(token)
    if own and any(token.startswith(b) and len(token) - len(b) <= 3 for b in _GLOSSARY[own]):
        return None
    for position in range(4, len(token) - 3):
        tail = token[position:]
        concept = _concept(tail)
        # "gegruendet" ends in "endet" but is no compound.
        if concept and concept != "expiry":
            return _term(token[:position].rstrip("s") or token[:position]), concept
    head = own
    if head:
        beginning = max((b for b in _GLOSSARY[head] if token.startswith(b)), key=len, default="")
        rest = token[len(beginning) :].removeprefix("s").removeprefix("en").removeprefix("n")
        if len(rest) >= 5 and rest not in {"ungen"}:
            return head, _term(rest)
    return None


def _tokens(text: str) -> list[str]:
    return [token for token in tokenize(fold(text)) if token not in _STOPWORDS]


@lru_cache(maxsize=1024)
def index_terms(text: str) -> tuple[str, ...]:
    """Terms under which a text can be found: stems, concepts and compound parts."""
    terms: list[str] = []
    for token in _tokens(text):
        terms.append(_term(token))
        if stem(token) != terms[-1]:
            terms.append(stem(token))
        terms.extend(_compound_parts(token) or ())
    return tuple(terms)


def states_obligation(text: str) -> bool:
    """True for texts and questions about what must or may be done."""
    return bool(_OBLIGATION.search(fold(text)))


def asks_for_past(text: str) -> bool:
    """True for questions about what actually happened, not about what was agreed."""
    folded = " ".join(tokenize(fold(text)))
    if _PAST_TIME.search(folded):
        return True
    happened = _PAST_TENSE.search(folded) or _PERFECT.search(normalize_text(text))
    return bool(happened) and not _COMMITMENT.search(folded)


def asks_for_present(text: str) -> bool:
    """True if a question is limited to the current state, for example by "derzeit"."""
    return bool(_PRESENT_TIME.search(fold(text)))


def has_negation(text: str) -> bool:
    return bool(_NEGATION.search(fold(text)))


def record_request(
    text: str, *, names_customer: bool = False, context_words: Iterable[str] = ()
) -> str:
    """Return the clauses that ask for concrete customers, contracts or tickets.

    A question about a rule for them ("Was ist bei kritischen Tickets zu tun?",
    "Welche Reaktionszeit gilt bei Tickets?") contains none.
    """
    ignored = {"tenant", *context_words}
    found: list[str] = []
    for clause in _CLAUSE_END.split(text):
        folded = " ".join(token for token in tokenize(fold(clause)) if token not in ignored)
        if _DEFINITION.search(folded):
            continue
        about_customer = names_customer and not (
            states_obligation(clause) or _ADVICE.search(folded)
        )
        concepts = {
            item for token in _tokens(clause) for item in _question_term(token).alternatives
        }
        contract_end = "contract" in concepts and _CONTRACT_END.search(folded)
        if about_customer or contract_end or _names_record_first(folded):
            found.append(clause.strip())
    return " ".join(found)


def _names_record_first(folded: str) -> bool:
    """The first subject after "welche", "zeig" or "gibt es" is a kind of record."""
    request = _RECORD_REQUEST.search(folded)
    words = request.group(1).split() if request else folded.split()
    # Without a request word only a bare list such as "Offene Tickets?" counts.
    if not request and not (words and _RECORD_STATE_WORDS.fullmatch(words[0])):
        return False
    for token in words:
        if token in _STOPWORDS:
            continue
        term = _question_term(token)
        # The last part of a German compound names the thing: "Kundendaten" are data.
        concepts = {term.parts[-1]} if term.parts else term.alternatives
        if concepts & _RECORD_CONCEPTS:
            return True
        is_state = _RECORD_STATES & {
            *term.alternatives,
            *term.parts,
        } or _RECORD_STATE_WORDS.fullmatch(token)
        if not (is_state or term.word == _SEGMENT):
            return False
    return False


@dataclass(frozen=True)
class QuestionTerm:
    """One content word: alternatives match fully, parts only if all are found."""

    word: str
    alternatives: frozenset[str]
    parts: tuple[str, ...] = ()
    weak: bool = False
    noun: bool = True

    def strength(self, terms: frozenset[str]) -> float:
        if self.parts:
            if self.word in terms:
                return 1.0
            found = sum(part in terms for part in self.parts)
            return 1.0 if found == len(self.parts) else _PARTIAL_MATCH * bool(found)
        if self.alternatives & terms:
            return 1.0
        # "Modul" is found in "Zusatzmodul".
        if len(self.word) >= 5 and any(term.endswith(self.word) for term in terms):
            return _SUBWORD_MATCH
        return 0.0


@dataclass(frozen=True)
class Question:
    text: str
    kind: QuestionType
    terms: tuple[QuestionTerm, ...]
    focus: QuestionTerm | None
    needs_time: bool
    about_past: bool = False

    def mentions(self, *concepts: str) -> bool:
        found = {item for term in self.terms for item in (*term.alternatives, *term.parts)}
        return bool(found & set(concepts))


def _question_term(token: str, *, noun: bool = True) -> QuestionTerm:
    parts = _compound_parts(token) or ()
    if any(part in _WEAK_TERMS for part in parts):
        parts = ()
    return QuestionTerm(
        word=stem(token),
        alternatives=frozenset({stem(token), _term(token)}),
        parts=parts,
        weak=bool({token, stem(token)} & _WEAK_TERMS) or _concept(token) in _WEAK_CONCEPTS,
        noun=noun,
    )


def parse_question(text: str, *, context_words: Iterable[str] = ()) -> Question:
    """Classify a question. Context words name the user's own tenant and carry no content."""
    folded = " ".join(tokenize(fold(text)))
    ignored = {"tenant", *context_words}
    words = re.findall(r"\w+", normalize_text(text))
    capitalized = {fold(word) for word in words if word[0].isupper() or word[0].isdigit()}
    uses_case = any(word[0].isupper() for word in words[1:])
    terms: dict[str, QuestionTerm] = {}
    for token in _tokens(text):
        if token not in ignored:
            noun = not uses_case or token in capitalized
            terms.setdefault(token, _question_term(token, noun=noun))
    if not any("contract" in (*term.alternatives, *term.parts) for term in terms.values()):
        # Only contracts "laufen" in the sense of a remaining term.
        for word in ("laeuft", "laufen"):
            terms.pop(word, None)

    focus: QuestionTerm | None = None
    match = _FOCUS.search(folded)
    if match:
        named = [terms[word] for word in match.group(1).split() if word in terms]
        focus = next((term for term in named if term.noun and term.word != _SEGMENT), None)
        if focus is not None and focus.weak:
            focus = None
    else:
        adjective = _FOCUS_ADJECTIVE.search(folded)
        if adjective:
            focus = terms.get(adjective.group(1))

    concepts = {item for term in terms.values() for item in (*term.alternatives, *term.parts)}
    needs_time = bool(_DEADLINE_QUESTION.search(folded)) or "deadline" in concepts
    if _PRICE_QUESTION.search(folded):
        terms.setdefault("preis", _question_term("preis"))
        concepts.add("price")
    if any("price" in term.alternatives for term in terms.values()):
        kind = QuestionType.PRICE
    elif concepts & {"contract", "renewal"}:
        kind = QuestionType.CONTRACT
    elif concepts & {"support", "incident", "escalation"}:
        kind = QuestionType.SUPPORT
    elif needs_time:
        kind = QuestionType.DEADLINE
    else:
        kind = QuestionType.GENERAL
    return Question(folded, kind, tuple(terms.values()), focus, needs_time, asks_for_past(text))


@dataclass(frozen=True)
class Coverage:
    share: float
    matched: tuple[str, ...]
    missing: tuple[str, ...]
    focus_found: bool

    @property
    def sufficient(self) -> bool:
        return self.focus_found and self.share >= MINIMUM_COVERAGE


@lru_cache(maxsize=1024)
def _source_terms(text: str) -> frozenset[str]:
    terms = set(index_terms(text))
    if _TIME_EXPRESSION.search(fold(text)):
        terms.add("deadline")
    return frozenset(terms)


class EvidenceChecker:
    """Weigh question words by rarity among the sources this user may read."""

    def __init__(self, visible_texts: Sequence[str]) -> None:
        self._documents = [_source_terms(text) for text in visible_texts]

    def _weight(self, term: QuestionTerm) -> float:
        total = len(self._documents)
        frequency = sum(term.strength(document) == 1.0 for document in self._documents)
        weight = math.log(1 + (total - frequency + 0.5) / (frequency + 0.5))
        if term.weak:
            return weight * _WEAK_WEIGHT
        return weight * (1.0 if term.noun else _NON_NOUN_WEIGHT)

    def check(self, question: Question, text: str) -> Coverage:
        source = _source_terms(text)
        covered = total = 0.0
        matched: list[str] = []
        missing: list[str] = []
        for term in question.terms:
            weight = self._weight(term)
            strength = term.strength(source)
            total += weight
            covered += weight * strength
            (matched if strength == 1.0 else missing).append(term.word)
        focus_found = question.focus is None or question.focus.strength(source) == 1.0
        if question.needs_time and "deadline" not in source:
            focus_found = False
        # Commitments and rules do not say what was actually achieved.
        if question.about_past and not _PAST_TIME.search(fold(text)):
            focus_found = False
        return Coverage(
            share=round(covered / total, 4) if total else 0.0,
            matched=tuple(matched),
            missing=tuple(missing),
            focus_found=focus_found,
        )
