"""Fixed wording rules. They need no agent and run while somebody types.

Each rule finds words that can be built in more than one way. A finding shows the exact words, why it
matters, two things somebody could build, and answers to choose from.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field

from .document import Document, Item, words

RULES = {
    "unmeasurable": "A word that cannot be measured",
    "open choice": "A choice left open",
    "missing number": "A missing number or unit",
    "missing actor": "Nobody is named",
    "no scenario": "No matching acceptance scenario",
    "two meanings": "A word with two meanings",
    "conflict": "A conflict with another requirement",
}


@dataclass
class Answer:
    label: str
    why: str
    wording: str


@dataclass
class Finding:
    """One place that could be read in two ways."""

    item: str
    item_id: str
    rule: str
    phrase: str
    why: str
    readings: list[str]
    answers: list[Answer]
    suggested: int = 0
    found_by: str = "Wording check"
    others: list[str] = field(default_factory=list)
    weight: int = 0
    id: str = ""

    def finish(self, body: str) -> "Finding":
        raw = "\n".join([self.rule, self.phrase.lower(), words(body)])
        self.id = hashlib.sha256(raw.encode()).hexdigest()[:12]
        return self

    def as_dict(self) -> dict:
        return {**asdict(self), "rule_name": RULES.get(self.rule, self.rule)}


def _family(pattern: str, why: str, readings: list[str], answers: list[tuple[str, str, str]], be: list[str]) -> dict:
    """`be` holds the answers for a word right after "be", as in "MUST be easy to use"."""
    return {"pattern": re.compile(rf"\b(?:{pattern})\b", re.I), "why": why, "readings": readings, "answers": answers,
            "be": [(label, reason, new) for (label, reason, _), new in zip(answers, be)],
            "after_be": re.compile(rf"\bbe (?:{pattern})\b(?: to \w+)?", re.I)}


# An answer's third part replaces the words that were found. "+" adds it to the end of the sentence and
# takes the found words out.
FAMILIES = [
    _family(
        r"as quickly as possible|as soon as possible|quickly|quick|fast(?:er)?|promptly|immediately|instantly|soon|"
        r"in a timely manner|timely|responsive|without delay|real[- ]time",
        "Nobody can test this word, because everybody pictures a different time.",
        ["It happens on the screen, in seconds, with nobody in between.",
         "Somebody handles it later the same day."],
        [("Within 5 seconds", "Fits something that a person waits for.", "+within 5 seconds"),
         ("Within 1 minute", "Fits a message or work in the background.", "+within 1 minute"),
         ("Within 1 working day", "Fits a step that a person has to do.", "+within 1 working day")],
        ["answer within 5 seconds", "answer within 1 minute", "be done within 1 working day"],
    ),
    _family(
        r"easy|easily|simple|simply|user[- ]friendly|intuitive|intuitively|convenient|convenienty|seamless(?:ly)?|"
        r"straightforward|effortless(?:ly)?",
        "What is easy for one person is not for another, so nobody can say when it is done.",
        ["It takes only a few steps.", "A new person can do it without help."],
        [("In 3 steps or fewer", "You can count the steps.", "+in 3 steps or fewer"),
         ("In under 2 minutes, without help", "You can watch a new person try it.",
          "+in under 2 minutes, without help, the first time they try")],
        ["take 3 steps or fewer", "let a new person finish in under 2 minutes, without help"],
    ),
    _family(
        r"secure|securely|safe|safely|protected",
        "This can mean who may see it, or how it is stored.",
        ["Only people who signed in can see it.", "It is encrypted where it is stored and while it is sent."],
        [("Only after signing in", "Says who may see it.", "+only for people who are signed in and allowed to see it"),
         ("Encrypted", "Says how it is stored and sent.", "+encrypted where it is stored and while it is sent")],
        ["be open only to people who are signed in and allowed to see it",
         "be encrypted where it is stored and while it is sent"],
    ),
    _family(
        r"robust|reliable|reliably|scalable|efficient|efficiently|appropriate|appropriately|properly|correctly|"
        r"adequate|sufficient|better|good|nice|modern|flexible|reasonable|optimal|high quality|smooth(?:ly)?",
        "This is an opinion, so a test cannot say yes or no.",
        ["It works in the normal case.", "It also works when something goes wrong, such as no network."],
        [("Works in 99 of 100 tries", "You can count it.", "+in at least 99 of 100 tries"),
         ("Works, and says so when it fails", "Covers the case that something goes wrong.",
          "+and MUST say what failed and what to do next when it does not work")],
        ["work in at least 99 of 100 tries", "work, and MUST say what failed and what to do next when it does not"],
    ),
]
AMOUNT = re.compile(
    r"\b(a few|few|several|many|some|multiple|various|a lot of|lots of|numerous|"
    r"often|regularly|periodically|frequently|occasionally)\b", re.I)
RECENT = re.compile(r"\brecent (\w+)\b", re.I)
LIMIT = re.compile(r"\b(limits?|limited|maximum|minimum|threshold|cap)\b", re.I)
NUMBER = re.compile(r"\b\d+(?:[.,]\d+)?\b|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve|zero|once|twice)\b",
                    re.I)
BARE_TIME = re.compile(r"\b(within|after|every|for|at least|at most)\s+(\d+)\b(?=\s*(?:[.,;:]|$|and\b|or\b))", re.I)
UNCLEAR_MARK = re.compile(r"\[NEEDS CLARIFICATION:?\s*([^\]]*)\]", re.I)
TAIL = re.compile(r",?\s*\b(etc\.?|and so on|and more|or similar|or something like that|as needed|if possible|"
                  r"if needed|when necessary|where appropriate|as appropriate|as required|TBD|to be decided|to be defined)"
                  r"(?![\w])", re.I)
WHO = r"(?:the |a |an |each |every )?[A-Za-z][\w-]*"
EITHER = re.compile(rf"(?<![\w,])({WHO}) (and/or|or) ((?:the |a |an )?[A-Za-z][\w-]*)", re.I)
PASSIVE = re.compile(
    r"\bMUST (?:NOT )?be (approved|checked|reviewed|verified|confirmed|decided|accepted|rejected|assigned|validated|"
    r"handled|processed|notified|informed|told|updated|cleaned|moderated)\b(?![^.]*\bby\b)", re.I)
NOBODY = re.compile(r"\b(someone|somebody|people)\b(?= (?:MUST|should|can|will)\b)", re.I)
STOP = set(
    "the a an and or of to in on for with that this these those be is are was were must not it its their they them when "
    "then given if as at by from into each every any all can may will should has have had system user users person able "
    "so than same one two which who what where how about after before only also more no yes does do did up out own "
    "other another same".split())
_STOP_STEMS = None


def stem(word: str) -> str:
    word = word.lower()
    for end in ("ations", "ation", "ings", "ing", "ied", "ies", "ed", "es", "s"):
        if word.endswith(end) and len(word) - len(end) >= 3:
            return word[: -len(end)] + ("y" if end in ("ied", "ies") else "")
    return word


def key_words(text: str) -> set[str]:
    return {stem(w) for w in re.findall(r"[A-Za-z][A-Za-z-]{2,}", re.sub(r"[*`]", "", text)) if w.lower() not in STOP}


def _put(body: str, found: re.Match, new: str) -> str:
    """The body with the found words replaced. "+" moves the new words to the end of the sentence,
    unless a part with "when" or "if" follows: there they would read as if they belonged to that part."""
    if new.startswith("+") and re.match(r",?\s*(when|if|after|before|while|once|unless|until|as soon as)\b", body[found.end():], re.I):
        new = new[1:]
    if not new.startswith("+"):
        return body[: found.start()] + new + body[found.end():]
    new = new[1:]
    before, after = body[: found.start()].rstrip(), body[found.end():]
    joined = before + ("" if re.match(r"[.,;:!?]", after) else " ") + after.lstrip() if after.strip() else before
    cut = re.search(r"[.;](?=\s|$)", joined[len(before):])
    at = len(before) + cut.start() if cut else len(joined.rstrip())
    glue = " " if not new.startswith(("and MUST",)) else ", "
    result = joined[:at].rstrip(" ,") + glue + new + joined[at:]
    return re.sub(r" {2,}", " ", re.sub(r",\s*,", ",", result))


def _answers(body: str, found: re.Match, options: list[tuple[str, str, str]]) -> list[Answer]:
    return [Answer(label, why, _put(body, found, new)) for label, why, new in options]


def _quoted(body: str, at: int) -> bool:
    """Words between quotation marks or backticks are examples of words and are left alone."""
    before = re.sub(r"(?<=\w)'(?=\w)", "", body[:at])
    return before.count('"') % 2 == 1 or before.count("`") % 2 == 1 or before.count("\u201c") > before.count("\u201d")


def check_text(body: str, item: str = "", item_id: str = "", requirement: bool = True) -> list[Finding]:
    """The findings in one text, looked at alone. This is what runs while somebody types."""
    found: list[Finding] = []
    taken: list[tuple[int, int]] = []

    def add(match: re.Match, rule: str, why: str, readings: list[str], answers: list[Answer]) -> None:
        if _quoted(body, match.start()) or any(a < match.end() and match.start() < b for a, b in taken):
            return
        taken.append(match.span())
        found.append(Finding(item, item_id, rule, match.group().strip(" ,"), why, readings, answers).finish(body))

    for match in UNCLEAR_MARK.finditer(body):
        about = match.group(1).strip().rstrip("?") or "this point"
        options = re.split(r"\s*[,/]\s*(?:or\s+)?|\s+or\s+", about.split(" - ")[-1]) if " - " in about else []
        options = [option.strip() for option in options if 1 < len(option.strip()) < 40][:3]
        if len(options) < 2:
            options = ["what the simplest version needs", "what most similar products do"]
        add(match, "open choice", f"The spec itself says that this is not decided: {about}.",
            [f"It is built with {options[0]}.", f"It is built with {options[1]}."],
            [Answer(o[0].upper() + o[1:], "Named in the spec." if " - " in about else "A starting point to decide on.",
                    _put(body, match, o)) for o in options])
    for family in FAMILIES:
        for match in family["after_be"].finditer(body):
            add(match, "unmeasurable", family["why"], family["readings"], _answers(body, match, family["be"]))
        for match in family["pattern"].finditer(body):
            add(match, "unmeasurable", family["why"], family["readings"], _answers(body, match, family["answers"]))
    for match in RECENT.finditer(body):
        add(match, "missing number", "It does not say how long that is.", ["It means hours.", "It means weeks."],
            _answers(body, match, [("The last 24 hours", "A usual start.", f"{match.group(1)} from the last 24 hours"),
                                   ("The last 7 days", "For something that is used weekly.",
                                    f"{match.group(1)} from the last 7 days")]))
    for match in AMOUNT.finditer(body):
        word = match.group().lower()
        if re.match(r"(often|regularly|periodically|frequently|occasionally)", word):
            add(match, "missing number", "It does not say how often, so each person pictures another rhythm.",
                ["It happens every hour.", "It happens once a week."],
                _answers(body, match, [("Once a day", "A usual start.", "once a day"),
                                       ("Once an hour", "For something that changes a lot.", "once an hour")]))
        elif re.search(r"\bhow $", body[: match.start()], re.I):
            continue
        else:
            add(match, "missing number", "There is no number, so each person pictures a different one.",
                ["Three are enough.", "There can be a hundred."],
                _answers(body, match, [("Up to 3", "Small and quick to test.", "up to 3"),
                                       ("Up to 20", "Leaves room.", "up to 20")]))
    if requirement:
        for match in LIMIT.finditer(body):
            if not NUMBER.search(body):
                add(match, "missing number", "There is no number, so each person pictures a different limit.",
                    ["Two at the same time.", "Ten in a month."],
                    [Answer("2 at a time", "Simple to show and to test.", _end(body, "to at most 2 at the same time")),
                     Answer("10 in a calendar month", "Leaves room for busy weeks.",
                            _end(body, "to at most 10 in a calendar month"))])
    for match in BARE_TIME.finditer(body):
        add(match, "missing number", f"The number {match.group(2)} has no unit.",
            [f"{match.group(2)} minutes.", f"{match.group(2)} days."],
            [Answer(f"{match.group(2)} {unit}", why, body[: match.end()] + f" {unit}" + body[match.end():])
             for unit, why in (("minutes", "For something a person waits for."), ("days", "For something slower."))])
    for match in TAIL.finditer(body):
        rest = (body[: match.start()].rstrip(" ,") + body[match.end():]).strip()
        add(match, "open choice", "This leaves the rest to whoever builds it.",
            ["Only what is named here is built.", "The builder adds whatever seems useful."],
            [Answer("Only what is named", "Nothing is left open.", rest),
             Answer("Name the rest later", "Keeps the door open, and says so.",
                    rest.rstrip(".") + ". Anything else is out of scope for this feature.")])
    if requirement:
        for match in EITHER.finditer(body):
            one, word, two = match.groups()
            if not _same_sort(body, match) and word.lower() == "or":
                continue
            bare = re.sub(r"^(the|a|an|each|every) ", "", one, flags=re.I)
            add(match, "open choice", f'"{word}" leaves the choice to whoever builds it.',
                [f"Only {one.strip()}.", f"Both {one.strip()} and {two.strip()}."],
                [Answer(f"Only {one.strip()}", "The smaller thing to build.", _put(body, match, one)),
                 Answer(f"Only {two.strip()}", f"Leaves {bare} out.", _put(body, match, two)),
                 Answer("Both", "Nobody is left out.", _put(body, match, f"{one} and {two}"))])
        for match in PASSIVE.finditer(body):
            verb = match.group(1)
            add(match, "missing actor", f"It does not say who does this: who has {verb} it?",
                ["The system does it by itself, with a fixed rule.", "A person looks at it and decides."],
                [Answer("The system, by itself", "No screen for a person is needed.",
                        body[: match.end()] + " by the system" + body[match.end():]),
                 Answer("A person in the office", "Needs a screen and somebody's time.",
                        body[: match.end()] + " by a person in the office" + body[match.end():])])
        for match in NOBODY.finditer(body):
            add(match, "missing actor", f'"{match.group()}" can be anybody, so nobody knows who this is for.',
                ["Everybody can do it.", "Only the person who made it can do it."],
                [Answer("Every signed-in person", "The widest reading.", _put(body, match, "Every signed-in person")),
                 Answer("The person who made it", "The narrow reading.", _put(body, match, "The person who made it"))])
    return found


def _end(body: str, new: str) -> str:
    """Add words to the end of the first sentence."""
    cut = re.search(r"\.(?=\s|$)", body)
    at = cut.start() if cut else len(body.rstrip())
    return body[:at] + " " + new + body[at:]


PEOPLE = set("resident guard owner admin administrator manager customer visitor tenant member teammate editor author agent "
             "employee student teacher parent child buyer seller driver doctor patient nurse office email sms text message "
             "app page phone letter".split())


def _same_sort(body: str, match: re.Match) -> bool:
    """True when "X or Y" names two people or two channels after a verb, so that the choice is left open."""
    names = [re.sub(r"^(the|a|an|each|every) ", "", part, flags=re.I).lower().rstrip("s") for part in
             (match.group(1), match.group(3))]
    if not all(name in PEOPLE for name in names):
        return False
    return bool(re.search(r"\bMUST\b[^.]*$", body[: match.start()]))


def check_document(document: Document, glossary: list[dict] | None = None) -> list[Finding]:
    """Every finding in a document, the ones that most of it depends on first."""
    requirements = [item for item in document.items if item.kind == "requirement"]
    proofs = [(item, key_words(item.body)) for item in document.items if item.kind in ("scenario", "edge")]
    found: list[Finding] = []
    for item in requirements:
        found += check_text(item.body, item.key, item.id)
        if proofs and document.name == "spec.md":
            mine = key_words(item.body)
            if not any(len(mine & theirs) >= min(2, len(mine)) or item.id in proof.body for proof, theirs in proofs):
                subject = item.body.rstrip(".")
                found.append(Finding(
                    item.key, item.id, "no scenario", item.id,
                    "No scenario shows what should happen, so nobody can test it.",
                    ["It is built and works in the normal case only.", "It is left out, because no test asks for it."],
                    [Answer("Add a scenario that shows it", "You can change the words of the scenario afterwards.",
                            item.body),
                     Answer("Take it out of this feature", "It can come back in a later one.", "")],
                ).finish(item.body))
                found[-1].answers[0].label = "Add a scenario that shows it"
                found[-1].others = [subject]
        found += _glossary_clashes(item, glossary or [])
    found += _conflicts(requirements)
    found += _double_ids(requirements)
    for finding in found:
        item = document.find(finding.item)
        finding.weight = _weight(document, item) if item else 0
    order = {"conflict": 0, "two meanings": 1, "open choice": 2, "unmeasurable": 3, "missing number": 3,
             "missing actor": 4, "no scenario": 5}
    return sorted(found, key=lambda f: (-f.weight, order.get(f.rule, 9), f.item))


def _weight(document: Document, item: Item) -> int:
    """How much of the document depends on this item: mentions of its ID, and items about the same thing."""
    mine = key_words(item.body)
    total = 0
    for other in document.items:
        if other is item or not other.spoken:
            continue
        if item.id and item.id in other.refs:
            total += 3
        if len(mine & key_words(other.body)) >= 3:
            total += 1
    return total


def _glossary_clashes(item: Item, glossary: list[dict]) -> list[Finding]:
    found = []
    for entry in glossary:
        for avoid in entry.get("avoid", []):
            match = re.search(rf"\b{re.escape(avoid)}\b", item.body, re.I)
            if match and not _quoted(item.body, match.start()):
                word = entry["word"].lower()
                new = word.capitalize() if match.group()[0].isupper() else word
                found.append(Finding(
                    item.key, item.id, "two meanings", match.group(),
                    f'The word list says "{entry["word"]}" and avoids "{avoid}".',
                    [f'It means the same as "{word}": {entry["meaning"]}', "It is something else that has no name yet."],
                    [Answer(f'Use "{word}"', "One word for one thing.",
                            item.body[: match.start()] + new + item.body[match.end():])],
                ).finish(item.body))
                other = f"{match.group()} (not a {word})"
                found[-1].answers.append(Answer("It is something else", "Say so in the line.",
                                                item.body[: match.start()] + other + item.body[match.end():]))
    return found


_MEASURE = re.compile(r"(\d+(?:\.\d+)?)[\s-]*(seconds?|minutes?|hours?|days?|weeks?|months?|years?|%|items?|passes|lines?|"
                      r"characters?|times|people|requests?)", re.I)


def conflict_between(one: str, two: str) -> tuple[str, str] | None:
    """Two lines about the same thing with different numbers, or one that asks for what the other forbids."""
    words_one, words_two = key_words(_MEASURE.sub("", one)), key_words(_MEASURE.sub("", two))
    shared = words_one & words_two
    close = len(shared) >= 2 and len(shared) >= 0.5 * min(len(words_one), len(words_two))
    if not close:
        return None
    ones = {stem(unit): (number, text.group()) for text in _MEASURE.finditer(one) for number, unit in [text.groups()]}
    for text in _MEASURE.finditer(two):
        number, unit = text.groups()
        if stem(unit) in ones and ones[stem(unit)][0] != number and len(ones) == 1:
            return ones[stem(unit)][1], text.group()
    forbids = re.compile(r"\b(MUST NOT|never|cannot|can't|not allowed|no longer)\b", re.I)
    if bool(forbids.search(one)) != bool(forbids.search(two)) and len(shared) >= 0.7 * max(len(words_one), len(words_two)):
        first, second = forbids.search(one), forbids.search(two)
        return (first.group() if first else "MUST", second.group() if second else "MUST")
    return None


def _conflicts(requirements: list[Item]) -> list[Finding]:
    found = []
    for i, one in enumerate(requirements):
        for two in requirements[i + 1:]:
            clash = conflict_between(one.body, two.body)
            if clash:
                found.append(Finding(
                    two.key, two.id, "conflict", clash[1],
                    f'{one.id} says "{clash[0]}" and {two.id} says "{clash[1]}". Both cannot be true.',
                    [f"{one.id} counts: {one.body}", f"{two.id} counts: {two.body}"],
                    [Answer(f"{two.id} counts", f"{one.id} gets the same number.", two.body),
                     Answer(f"{one.id} counts", f"{two.id} gets the same number.", two.body.replace(clash[1], clash[0]))],
                    others=[one.key, one.body.replace(clash[0], clash[1])],
                ).finish(two.body + one.body))
    return found


def _double_ids(requirements: list[Item]) -> list[Finding]:
    found, seen = [], {}
    for item in requirements:
        if item.id in seen:
            found.append(Finding(
                item.key, item.id, "two meanings", item.id, f"Two requirements are called {item.id}.",
                [f"{item.id} is: {seen[item.id].body}", f"{item.id} is: {item.body}"],
                [Answer("Keep both lines as they are", "Give one of them a new number in the file.", item.body),
                 Answer("Take this one out", "Only the first one stays.", "")]).finish(item.body))
        seen.setdefault(item.id, item)
    return found
