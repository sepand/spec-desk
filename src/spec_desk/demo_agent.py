"""An agent for the demo and the tests. It follows fixed rules and is no AI.

It answers every kind of question in the same shapes as a real agent, always in the same way, so that the demo
works without an account and a test can say what should happen.
"""

from __future__ import annotations

import difflib
import re

from .wording import check_text, conflict_between, key_words

#: Words that dictation often gets wrong, with what was likely meant.
MISHEARD = {"garden": "guard", "viral": "Jira", "visitors path": "visitor pass", "get hub": "GitHub", "spark": "spec"}
WISH = re.compile(r"\b(should|need|want|show|let|must|add|make|give|send|tell|limit|keep)\b", re.I)
VAGUE = re.compile(r"^\W*(ok(ay)?|yes|yep|sure|fine|whatever|either|both are fine|you decide|don'?t care|idk|hm+)\W*$", re.I)

EXAMPLES = [
    (r"within 5 seconds", "Ana taps \"Make pass\" at 9:00:00. The pass is on the phone by 9:00:05."),
    (r"within 1 working day", "Ana asks on Monday at 9 AM. The office answers by Tuesday at 9 AM."),
    (r"refuse|at most 2|2 open", "Home 12 has 2 open passes. Ana asks for a third and sees \"Next one frees up at 6 PM\"."),
    (r"at most 10|10 passes|calendar month", "On March 20, home 12 asks for pass 11. It is refused until April 1."),
    (r"resident and the guard", "A pass ends at 6:00 PM. Ana and the guard on duty both get a message."),
    (r"able to (make|create) a (visitor )?pass", "On Monday, Ana in home 12 makes a pass for 7ABC123 and picks Saturday. The pass shows on the phone."),
    (r"expire|ends", "The pass for 7ABC123 ends at 6:00 PM. Ana gets a message by 6:01 PM."),
    (r"plate|look up", "The guard types 7ABC123 and sees \"Valid until 6:00 PM, home 12\"."),
    (r"free (visitor )?spot|spots are free|entrance", "At 5:10 PM the screen at the entrance says \"3 visitor spots free\"."),
    (r"close a", "Omar closes spot 4 at noon because of a leak. The screen goes from 3 to 2 free spots."),
    (r"pass", "Ana in home 12 types 7ABC123 and picks Saturday. The pass shows on the phone."),
]


def example_for(wording: str) -> str:
    for pattern, example in EXAMPLES:
        if re.search(pattern, wording, re.I):
            return example
    short = wording.strip().rstrip(".")
    return f"Ana does this on Monday at 9 AM, and this is what happens: {short[:1].lower()}{short[1:]}." if short else ""


def _plain(wording: str) -> str:
    """What the agent would build, in words that are close to the line."""
    text = re.sub(r"[*`]", "", wording).strip().rstrip(".")
    return f"I would build exactly this: {text[:1].lower()}{text[1:]}." if text else "I would build nothing for this."


def _only_spelling(before: str, after: str) -> bool:
    one, two = re.findall(r"\w+", before.lower()), re.findall(r"\w+", after.lower())
    if one == two:
        return True
    if len(one) != len(two) or re.findall(r"\d+", before) != re.findall(r"\d+", after):
        return False
    changed = [(a, b) for a, b in zip(one, two) if a != b]
    return len(changed) <= 2 and all(
        min(len(a), len(b)) > 3 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.8 for a, b in changed)


def _turn(**parts) -> dict:
    turn = {"same": False, "understood": "", "example": "", "differs": "", "leaves_out": "", "serves": "", "fits": "",
            "contradiction": {"earlier": "", "now": ""}, "terms": [], "question": "", "suggestions": [],
            "directions": [], "points": [], "ready": False}
    return {**turn, **parts}


def _point(wording: str, state: str, quote: str = "", changed: bool = False, odd: tuple[str, str] = ("", ""),
           example: str | None = None) -> dict:
    return {"quote": quote, "wording": wording, "example": example_for(wording) if example is None else example,
            "state": state, "changed": changed, "odd_word": {"word": odd[0], "likely": odd[1]}}


def _pick(findings: list, said: str):
    """The answer of the first finding that the person's words come closest to, or None."""
    numbers = {"two": "2", "three": "3", "five": "5", "ten": "10", "one": "1"}
    text = re.sub(r"\b(" + "|".join(numbers) + r")\b", lambda m: numbers[m.group().lower()], said, flags=re.I)
    mine = key_words(text) | set(re.findall(r"\d+", text))
    best, score = None, 0.0
    for answer in findings[0].answers:
        theirs = key_words(answer.label) | set(re.findall(r"\d+", answer.label))
        value = len(mine & theirs) + (5 if answer.label.lower() in text.lower() else 0)
        if value > score:
            best, score = answer, value
    return best


class DemoAgent:
    name = "Demo agent (fixed rules, no AI)"

    def ask(self, kind: str, data: dict) -> dict:
        return getattr(self, "_" + kind.replace("-", "_"))(data)

    # Conversations

    def _talk(self, data: dict) -> dict:
        before, after = data["before"], data["after"]
        talk = data["conversation"]
        points = data["points"]
        wording = points[0]["wording"] if points else after
        said = [line["text"] for line in talk if line["role"] == "person"]
        more = {}
        if data.get("serves"):
            more = {"serves": f"It serves {data['serves']}.", "fits": "It still does what the approved spec says."}
        if data.get("deleted") or not after.strip():
            if said and re.search(r"\b(no|back|keep)\b", said[-1], re.I) and not re.match(r"\W*yes", said[-1], re.I):
                return _turn(understood="Then I keep it, with the words it had before.", ready=True,
                             points=[_point(before, "settled", changed=True)], **more)
            if said:
                return _turn(understood="Then I will not build it.", ready=True,
                             points=[_point("", "settled", changed=True, example="")], **more)
            return _turn(understood=f"I would no longer build this: {before}", question="Do you want it gone?",
                         differs="Nobody gets this any more.", suggestions=["Yes, take it out", "No, put it back"],
                         points=[_point("", "guessed", example="")], **more)
        if not talk and _only_spelling(before, after):
            return _turn(same=True, understood=_plain(after), points=[_point(after, "settled")], **more)
        rule = data["kind"] in ("requirement", "task", "plan", "success")
        findings = check_text(wording, requirement=rule)
        if not said:
            differs = f"Before, it said: {before}" if before else "This line is new."
            if findings:
                one = findings[0]
                return _turn(
                    understood=f"{_plain(after)} I would read \"{one.phrase}\" like this: {one.readings[0]}",
                    example=example_for(after), differs=differs,
                    leaves_out=f"It does not say which one you mean. Somebody else could read it like this: {one.readings[1]}",
                    question=f'"{one.phrase}" leaves something open. Which one do you mean?',
                    suggestions=[answer.label for answer in one.answers[:3]], points=[_point(after, "guessed")], **more)
            return _turn(understood=_plain(after), example=example_for(after), differs=differs, ready=True,
                         points=[_point(after, "settled")], **more)
        answer = said[-1]
        mentioned = re.search(r"\b(?:is|means|mean|say|want)\b:?\s*(.*MUST.*)$", answer) or re.match(r"(.*\bMUST\b.*)$", answer)
        if mentioned:
            new = mentioned.group(1).strip()
        elif findings:
            choice = _pick(findings, answer)
            new = choice.wording if choice else wording.replace(findings[0].phrase, answer.strip().rstrip("."), 1)
        else:
            example = re.sub(r"^\W*(for example|example)\W*", "", answer, flags=re.I)
            return _turn(understood=f"So this is what you mean: {example}", example=example, ready=True,
                         points=[_point(wording, "settled", changed=True, example=example)], **more)
        for other in data.get("other_requirements", []):
            clash = conflict_between(other["text"], new)
            if clash and not any(other["id"] in line["text"] for line in talk):
                return _turn(
                    understood=f"{other['id']} and your answer do not fit together.",
                    contradiction={"earlier": f"{other['id']}: {other['text']}", "now": new},
                    question="Which one counts?",
                    suggestions=[f"{other['id']} counts", f"The new words count: {clash[1]}, not {other['id']}"],
                    points=[_point(wording, "guessed")], **more)
        left = check_text(new, requirement=rule)
        if left:
            return _turn(understood=f"So you mean this: {new}", example=example_for(new),
                         question=f'And "{left[0].phrase}"? Which one do you mean?',
                         suggestions=[a.label for a in left[0].answers[:3]], points=[_point(new, "guessed", changed=True)],
                         **more)
        return _turn(understood="So this is what you mean. I wrote it so that it can be tested.", example=example_for(new),
                     ready=True, points=[_point(new, "settled", changed=True)], **more)

    def _idea(self, data: dict) -> dict:
        idea, talk, points = data["idea"], data["conversation"], [dict(p) for p in data["points"]]
        known = {also.lower(): entry["word"] for entry in data["glossary"] for also in entry.get("also", [])}
        said = [line["text"] for line in talk if line["role"] == "person"]
        if not points:
            chosen = next((d["name"] for d in data.get("directions", []) if said and d["name"] in said[-1]), "")
            wants = WISH.search(idea)
            if not wants and not chosen:
                return _turn(
                    understood="You told me about a problem. There is more than one way to solve it.",
                    directions=[
                        {"name": "Show it", "gives": "Everybody sees how things stand now.", "costs": "One page, and somebody has to look at it."},
                        {"name": "Send a message", "gives": "People hear about it without looking.", "costs": "Messages can become too many."},
                        {"name": "Set a rule", "gives": "The problem cannot happen again.", "costs": "Somebody has to handle the exceptions."}],
                    question="Which direction fits best?", suggestions=["Show it", "Send a message", "Set a rule"])
            before = ""
            for quote in self._split(chosen + ". " + idea if chosen else idea):
                if not WISH.search(quote) and quote != self._split(idea)[-1]:
                    before = f"{before} {quote}".strip()  # background, kept with the wish that follows
                    continue
                points.append({**self._read(quote, known), "quote": f"{before} {quote}".strip()})
                before = ""
            return self._next(points, "I read your idea as the points next to this.", "")
        answer = said[-1] if said else ""
        about = data.get("about")
        if about is not None and 0 <= about < len(points):
            at = about
        else:
            at = next((i for i, p in enumerate(points) if p["odd_word"]["word"]), None)
            if at is None:
                at = next((i for i, p in enumerate(points) if p["state"] != "settled" and check_text(p["wording"])),
                          len(points) - 1)
        point = points[at]
        for other in points:
            other["changed"] = False
        new_wish = re.match(r"\W*(also|and another thing|one more thing)\b[\s,:]*(.+)", answer, re.I)
        if new_wish:
            points.append({**self._read(new_wish.group(2), known), "changed": True})
            return self._next(points, "I added that as a new point.", "")
        if VAGUE.match(answer) and not re.match(r"\W*(yes|yep)", answer, re.I):
            return self._next(points, "That does not tell me which one you mean, so I am asking again.", "")
        odd = point["odd_word"]
        if odd["word"] and odd["likely"] and re.match(r"\W*(yes|yep|right)", answer, re.I):
            point.update(wording=re.sub(rf"\b{re.escape(odd['word'])}\b", odd["likely"], point["wording"], flags=re.I),
                         odd_word={"word": "", "likely": ""}, changed=True)
            point["example"] = example_for(point["wording"])
            point["state"] = "settled" if not check_text(point["wording"]) else "guessed"
            return self._next(points, f"Good. In this project, \"{odd['word']}\" means {odd['likely']}.", "")
        findings = check_text(point["wording"])
        if re.search(r"\bMUST\b", answer):
            point["wording"] = answer.strip()
        elif findings:
            choice = _pick(findings, answer)
            point["wording"] = choice.wording if choice else point["wording"].replace(findings[0].phrase, answer.strip("."), 1)
        elif re.match(r"\W*(yes|right|that'?s it)", answer, re.I):
            pass
        else:
            point["wording"] = self._requirement(answer)
        point.update(changed=True, example=example_for(point["wording"]), odd_word={"word": "", "likely": ""})
        point["state"] = "settled" if not check_text(point["wording"]) else "guessed"
        return self._next(points, f"So you mean this: {point['wording']}", point["example"])

    @staticmethod
    def _split(idea: str) -> list[str]:
        parts = re.split(r"(?<=[.!?])\s+|\n+|\s+(?:and then|then also|also)\s+", idea.strip())
        parts = [part.strip() for part in parts if part.strip(" .")]
        if len(parts) == 1 and len(parts[0].split()) > 14:
            parts = [part.strip() for part in re.split(r"\s+and\s+", parts[0]) if part.strip()]
        return parts

    @staticmethod
    def _requirement(quote: str) -> str:
        text = quote.strip().rstrip(".!")
        text = re.sub(r"^(and|so|then|please|i want|i need|we need|we want|it should|maybe)\s+(to\s+)?", "", text, flags=re.I)
        text = re.sub(r"\bmust\b", "MUST", text)
        rules = [
            (r"^(.*?\bfree (?:visitor )?spots?)\b.*$", "The system MUST show how many visitor spots are free"),
            (r"^(?:the )?(\w+) (?:should be able to|can|could) close (?:one|a spot|it).*$", r"The \1 MUST be able to close a visitor spot"),
            (r"^keep it (?:quick|fast).*$", "The number MUST change within 5 seconds after a car comes or goes"),
            (r"^limit (?:it|them).*$", "The system MUST limit passes per home"),
            (r"^(?:let|tell) the (\w+) (?:know )?when (.*)$", r"The system MUST tell the \1 when \2"),
            (r"^people who (.*?) need (.*)$", r"People who \1 MUST have \2"),
            (r"^((?:the |a |an )?\w+) needs? (.*)$", r"\1 MUST have \2"),
            (r"^(.*?) should (not )?(.*)$", lambda m: f"{m.group(1)} MUST {'NOT ' if m.group(2) else ''}{m.group(3)}"),
        ]
        for pattern, new in rules:
            if "MUST" not in text and re.match(pattern, text, re.I):
                text = re.sub(pattern, new, text, flags=re.I)
                break
        else:
            if not re.search(r"\bMUST\b", text):
                text = f"The system MUST {text[:1].lower()}{text[1:]}"
        return text[:1].upper() + text[1:] + "."

    def _read(self, quote: str, known: dict[str, str]) -> dict:
        wording, odd, state = self._requirement(quote), ("", ""), "understood"
        for word, meaning in known.items():
            wording = re.sub(rf"\b{re.escape(word)}\b", meaning, wording, flags=re.I)
        for word, likely in MISHEARD.items():
            if word not in known and re.search(rf"\b{word}\b", wording, re.I):
                odd, state = (word, likely), "not understood"
                break
        if state == "understood" and check_text(wording):
            state = "guessed"
        return _point(wording, state, quote=quote, odd=odd)

    def _next(self, points: list[dict], understood: str, example: str) -> dict:
        example = example or next((p["example"] for p in points if p["example"]), "")
        for point in points:
            if point["odd_word"]["word"]:
                word, likely = point["odd_word"]["word"], point["odd_word"]["likely"]
                return _turn(understood=understood, example=example, points=points,
                             question=f'You said "{word}". I read that as "{likely}". Is that right?',
                             suggestions=[f"Yes, {likely}", f"No, I mean something else than {likely}"])
        for point in points:
            findings = check_text(point["wording"]) if point["state"] != "settled" else []
            if findings:
                return _turn(understood=understood, example=example, points=points,
                             question=f'"{findings[0].phrase}" in "{point["quote"]}" can mean two things. Which one do you mean?',
                             suggestions=[a.label for a in findings[0].answers[:3]])
        for point in points:
            if point["state"] not in ("settled",):
                point["state"] = "understood"
        return _turn(understood=understood + " I have no more questions.", example=example, points=points, ready=True)

    # Read-back

    def _read_back(self, data: dict) -> dict:
        findings = check_text(data["wording"])
        guesses = [f'What "{f.phrase}" means. I took this: {f.readings[0]}' for f in findings]
        return {"would_build": _plain(data["wording"]), "example": data["example"] or example_for(data["wording"]),
                "guesses": guesses}

    def _compare_readings(self, data: dict) -> dict:
        if data["guesses"]:
            findings = check_text(data["wording"])
            return {"same": False, "difference": f"The second agent had to guess. {data['guesses'][0]}",
                    "question": "Which one do you mean?",
                    "suggestions": [a.label for a in findings[0].answers[:3]] if findings else []}
        return {"same": True, "difference": "", "question": "", "suggestions": []}

    # Other questions

    def _check(self, data: dict) -> dict:
        found = []
        for line in data["requirements"]:
            match = re.search(r"\bone answer\b", line["text"], re.I)
            if match and "within" not in line["text"]:
                text = line["text"].rstrip(".")
                found.append({
                    "id": line["id"], "words": match.group(), "rule": "missing number",
                    "why": "It does not say how long the guard waits for the answer.",
                    "readings": ["The guard sees it at once, while the car waits.", "It may take a while to load."],
                    "answers": [{"label": "Within 2 seconds", "why": "A car is waiting at the gate.",
                                 "wording": f"{text}, within 2 seconds."},
                                {"label": "Within 10 seconds", "why": "Works with a slow network.",
                                 "wording": f"{text}, within 10 seconds."}]})
        return {"findings": found}

    def _terms(self, data: dict) -> dict:
        words = [
            ("Quota", "how much of something may be used in a set time", "limit it", "a quota of 2 open passes per home, with a message when it is used up", "Quota"),
            ("Occupancy", "how many spots are in use right now", "which spot is free", "a live occupancy count that changes within 5 seconds", "Occupancy"),
            ("Grace period", "extra time before a rule is applied", "when it runs out", "a 15-minute grace period before a pass counts as expired", "Grace period"),
            ("Self-service", "people do it without staff", "an easy way", "self-service, with no step in the office", "Self-service"),
            ("Access control", "rules for who may enter", "give visitors parking", "access control by plate at the gate", "Access control"),
            ("Parking guidance", "signs that lead drivers to a free spot", "show the free spots", "a sign at the entrance with the number of free spots", "Parking guidance and information"),
            ("Notification", "a message that the system sends by itself", "tell the guard", "a notification within 1 minute after a pass ends", "Notification system"),
            ("Overstay", "staying after the permission ended", "not said", "what happens when a car stays too long", "Overstaying"),
            ("Overbooking", "giving out more than there is", "not said", "no overbooking, even when 2 people ask at the same time", "Overselling"),
            ("Audit trail", "a list of who did what and when", "not said", "an audit trail for closed spots", "Audit trail"),
        ]
        return {"problems": [
                    {"problem": "Nobody can see what is free.", "sign": "Drivers ask or drive around."},
                    {"problem": "There is not enough room.", "sign": "Every spot is taken, even when people can see them."}],
                "terms": [{"word": w, "meaning": m, "names": n, "lets_you_ask": a, "article": t} for w, m, n, a, t in words],
                "fields": [
                    {"field": "Libraries", "carries_over": "A reading room shows how many seats are free.", "stops": "People leave a seat on foot, and a car can be left behind."},
                    {"field": "Hotels", "carries_over": "A room can be closed for repair and comes back later.", "stops": "Hotel rooms are booked for days, and parking for hours."}],
                "leaves_out": ["What happens when the count is wrong.", "Who may open a closed spot again."]}

    def _rewrite(self, data: dict) -> dict:
        text = data["idea"].strip()
        for term in data["terms"]:
            if term["names"].lower() in text.lower():
                text = re.sub(re.escape(term["names"]), f"{term['names']} ({term['word'].lower()})", text, count=1, flags=re.I)
            else:
                text = f"{text.rstrip('.')}. I want {term['lets_you_ask']}."
        return {"text": text}

    def _sort(self, data: dict) -> dict:
        lines = []
        for line in data["lines"]:
            text = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s*", "", line["text"]).strip()
            parts = [part for part in re.split(r";\s+|\.\s+(?=[A-Z])|,?\s+and\s+(?=(?:guards?|residents?|the system|visitors?)\b)", text)
                     if part.strip()] if text and not text.startswith(("#", "//")) and not text.endswith(":") else []
            lines.append({"number": line["number"], "repeats": [], "conflicts": [],
                          "requirements": [self._requirement(part) for part in parts]})
        return {"lines": lines}

    def _scenarios(self, data: dict) -> dict:
        found = []
        for one in data["requirements"]:
            parts = [p.strip().rstrip(".") for p in re.split(r"(?<=[.!?])\s+", one["example"]) if p.strip()]
            given = parts[0] if len(parts) > 2 else "the normal case"
            rest = parts[1:] if len(parts) > 2 else parts
            then = rest[-1] if rest else one["text"].rstrip(".")
            when = rest[0] if len(rest) > 1 else "somebody tries it"
            when, _, more = when.partition(" and sees ") if len(rest) == 1 else (when, "", "")
            found.append({"id": one["id"], "given": given[:1].lower() + given[1:] if given[:4] in ("The ", "the ") else given,
                          "when": when, "then": then})
        return {"scenarios": found}

    def _features(self, data: dict) -> dict:
        groups = [("Make and see a pass", "A resident makes a pass alone and sees when it ends.", r"pass|resident|plate number"),
                  ("Check a plate at the gate", "A guard types a plate and gets one answer.", r"guard|gate|look up|plate"),
                  ("Messages", "People hear about what changed in time.", r"message|notif|tell|email|remind"),
                  ("Reports for the office", "The office sees what was used.", r"report|office|export|list of")]
        every = [r["id"] for r in data["requirements"]
                 if re.search(r"\b(every page|all pages|every screen|keyboard|everywhere)\b", r["text"], re.I)]
        found: dict[str, dict] = {}
        for line in data["requirements"]:
            if line["id"] in every:
                continue
            scores = [(len(re.findall(pattern, line["text"], re.I)), -i, name, result)
                      for i, (name, result, pattern) in enumerate(groups)]
            best = max(scores)
            name, result = (best[2], best[3]) if best[0] else ("Everything else", "The smaller wishes work too.")
            found.setdefault(name, {"name": name, "result": result, "requirements": [], "needs": []})["requirements"].append(line["id"])
        ordered = [found[name] for name in [g[0] for g in groups] + ["Everything else"] if name in found]
        for feature in ordered[1:]:
            feature["needs"] = [ordered[0]["name"]]
        return {"features": ordered, "everywhere": every}

    def _brief(self, data: dict) -> dict:
        text = data["words"].strip()
        parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]

        def about(pattern: str) -> str:
            return " ".join(part for part in parts if re.search(pattern, part, re.I)) or "Not said yet"

        return {"who": about(r"\b(people|resident|guard|for|team|user)\b"),
                "problem": about(r"\b(problem|because|hard|slow|cannot|can't|nobody|lose|lost)\b"),
                "how_we_know": about(r"\b(works when|know|measure|fewer|less than|within|\d+)\b"),
                "left_out": about(r"\b(not|no|without|later|never)\b")}

    def _compare_code(self, data: dict) -> dict:
        text, mine = data["requirement"], key_words(data["requirement"])
        best, score = None, 0
        for part in data["parts"]:
            for line in part["lines"]:
                theirs = key_words(re.sub(r"[_./(){}=:,'\"]", " ", line["text"]))
                value = len(mine & theirs)
                if value > score and not line["text"].lstrip().startswith(("import", "from")):
                    best, score = {"file": part["file"], "line": line["number"], "text": line["text"]}, value
        empty = {"today": "", "after": "", "must_stay": [], "unexplained": ""}
        if not best or score < 2:
            return {"result": "new", "reason": "No part of the code talks about this.", "places": [], **empty}
        wanted, has = re.findall(r"\b\d+\b", text), re.findall(r"\b\d+\b", best["text"])
        if wanted and has and not set(wanted) & set(has):
            return {"result": "changes something", "reason": f"The code uses {has[-1]} where the requirement says {wanted[0]}.",
                    "places": [best], "today": f"The code does this with {has[-1]}: {best['text'].strip()}",
                    "after": text, "must_stay": ["Everything else in this file works as before."],
                    "unexplained": f"Nobody wrote down why it is {has[-1]} today."}
        return {"result": "already there", "reason": "The code does this.", "places": [best], **empty}
