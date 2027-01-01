"use strict";
/* The views of the page. Each one asks the server for what it shows and returns elements. */

const params = (more) => { const p = project(); return { project: p.path, feature: feature(p), ...more }; };
const lead = (...text) => h("p", { class: "lead" }, text);
const empty = (title, text, ...more) => h("div", { class: "card empty" }, h("h2", {}, title), h("p", {}, text), h("div", { class: "row" }, more));
const button = (text, onclick, kind, more) => h("button", { type: "button", class: `btn ${kind || ""}`, onclick, ...more }, text);
const quiet = (text, onclick, more) => h("button", { type: "button", class: "small", onclick, ...more }, text);

function noFeature() {
  return [h("h1", {}, "There is no spec yet"), empty("Start one with Spec Kit, or from an idea", "Spec Desk shows the folder specs/ of your project. In Claude Code, /speckit-specify writes the first spec. You can also say your idea here in your own words.",
    h("a", { class: "btn go", href: link("idea", { p: project().path }) }, "Say an idea"))];
}

/* Inbox */

function entryRow(entry, others) {
  const href = link(entry.view === "questions" && entry.feature === "product" ? "features" : entry.view === "read" && entry.feature === "product" ? "features" : entry.view,
    { p: entry.project, f: entry.feature === "product" ? "" : entry.feature, d: entry.document, item: entry.key, open: entry.view === "read" && entry.kind !== "clash" ? entry.key : "" });
  return h("li", {}, h("a", { href }, h("div", {}, h("h3", {}, entry.title), h("span", {}, `${entry.detail} ${others ? `Waits for ${entry.who.join(" or ")}.` : ""}`)),
    h("div", { class: "from" }, tag(entry.source, ["clash", "jira", "edit"].includes(entry.kind) ? "bad" : ""), h("small", {}, entry.project_name))));
}

async function viewInbox() {
  const only = state.local.only || "";
  const show = (list) => list.filter((e) => !only || e.project === only);
  const box = state.inbox, mine = show(box.mine), others = show(box.others), ideas = show(box.ideas);
  const filter = state.start.projects.length > 1 && h("div", { class: "tabs", role: "group", "aria-label": "Show" }, [["", "All projects"], ...state.start.projects.map((p) => [p.path, p.name])].map(([path, name]) =>
    h("button", { "aria-pressed": String(only === path), onclick: () => { state.local.only = path; refresh(true); } }, name)));
  return [h("h1", {}, mine.length ? `${count(mine.length, "thing")} ${mine.length === 1 ? "waits" : "wait"} on you` : "Nothing waits on you"),
    lead("The app fills this list by itself from all your projects. Only you see it. What keeps a teammate waiting comes first."), filter,
    mine.length ? h("section", { class: "card", "aria-label": "Waits on you" }, h("ul", { class: "todo" }, mine.map((e) => entryRow(e)))) : empty("All done", "Read a spec, or say your next idea.", h("a", { class: "btn go", href: "#/read" }, "Read a spec"), h("a", { class: "btn", href: "#/idea" }, "Say an idea")),
    ideas.length ? [h("h2", {}, "Your private ideas"), h("section", { class: "card" }, h("ul", { class: "todo" }, ideas.map((i) => h("li", {}, h("a", { href: link("idea", { p: i.project, i: i.id }) }, h("div", {}, h("h3", {}, i.text), h("span", {}, "Only you can see this until you add it to the project.")), tag("Private"))))))] : null,
    others.length ? [h("h2", {}, "Waiting for others"), h("section", { class: "card" }, h("ul", { class: "todo" }, others.map((e) => entryRow(e, true))))] : null];
}

/* Reading and editing */

const KINDS = { story: "Story", scenario: "", requirement: "", success: "", edge: "", task: "", plan: "", entity: "Thing", assumption: "Assumed", feature: "" };

async function viewRead() {
  const p = project(), f = feature(p);
  if (!f) return noFeature();
  const info = await ask("feature", { project: p.path, feature: f });
  const name = info.documents.some((d) => d.name === state.route.d) ? state.route.d : info.documents[0].name;
  const doc = await ask("document", { project: p.path, feature: f, name });
  const openKey = state.route.open;
  const toRead = doc.items.filter((i) => i.new);
  const waiting = doc.items.filter((i) => i.state === "not agreed").length + doc.gone.length;
  const jump = (id) => {
    const story = id.match(/^User Story (\d+)$/), wanted = story ? `US${story[1]}` : id;
    const here = doc.items.find((i) => i.id === wanted);
    if (here) return go("read", { p: p.path, f, d: name, item: here.key });
    const other = /^T\d/.test(wanted) ? "tasks.md" : "spec.md";
    return go("read", { p: p.path, f, d: other, item: wanted.toLowerCase() });
  };
  const context = { p, f, name, doc, jump, me: p.me }, opened = openKey && (doc.items.find((i) => i.key === openKey) || doc.gone.find((i) => i.key === openKey));
  if (opened) context.talk = await loadTalk(context, openKey, opened.record);
  let phase = "";
  return [pickers("read", true), h("h1", {}, info.title),
    h("div", { class: "tabs", role: "group", "aria-label": "Document" }, info.documents.map((d) => h("button", { "aria-pressed": String(d.name === name), onclick: () => go("read", { p: p.path, f, d: d.name }) }, NAMES[d.name], d.state ? docTag(d.state) : null))),
    h("p", { class: "soft facts" }, `Version ${doc.version}. ${info.starter} started this feature. `, waiting ? h("b", {}, `${count(waiting, "line")} not agreed yet.`) : doc.clashes.length ? "" : "Every line is agreed or unchanged."),
    doc.clashes.map((c) => clashCard(c, context)),
    toRead.length ? h("div", { class: "notice" }, h("p", {}, h("b", {}, `${count(toRead.length, "line")} changed since you last read this. `), "They are marked on the left."), quiet("I have read it", () => act(() => ask("mark_read", { project: p.path, feature: f, name }), "Marked as read"))) :
      doc.first_time ? h("div", { class: "notice" }, h("p", {}, "When you have read this, say so. Later the page marks only what changed."), quiet("I have read it", () => act(() => ask("mark_read", { project: p.path, feature: f, name }), "Marked as read"))) : null,
    h("section", { class: "card document", "aria-label": NAMES[name] }, doc.items.map((item) => {
      const rows = [];
      if (item.kind === "task" && item.parent !== phase) phase = item.parent;
      rows.push(itemRow(item, context, item.key === openKey));
      return rows;
    }), doc.gone.map((g) => h("div", { class: "item gone", "data-item": g.key, tabindex: "-1" }, h("code", {}, g.id), h("div", {}, h("p", {}, h("del", {}, g.before)), h("p", { class: "note" }, "This line was deleted."), g.key === openKey ? talkBox(context, g.key) : null),
      h("div", { class: "side" }, itemTag(g.state), g.key !== openKey && quiet("Talk it through", () => go("read", { p: p.path, f, d: name, item: g.key, open: g.key })))))),
    name !== "plan.md" && addBox(context)];
}

function addBox({ p, f, name }) {
  const kind = name === "tasks.md" ? "task" : "requirement", key = `add:${f}:${name}`;
  return h("details", { class: "card", "data-id": key }, h("summary", {}, `Add a ${kind}`), h("div", { class: "form" }, h("label", {}, "Say it in any words. The agent talks it through with you.", field(key, { rows: 2 })),
    h("div", { class: "row" }, button("Add it and talk it through", async () => {
      const made = await act(() => askSure("add_item", { project: p.path, feature: f, name, kind, text: typed(key) }));
      if (made) { forget(key); const doc = await ask("document", { project: p.path, feature: f, name }); const item = doc.items.find((i) => i.record === made.record); go("read", { p: p.path, f, d: name, item: item?.key, open: item?.key }); }
    }, "go"))));
}

function itemRow(item, context, open) {
  const { p, f, name, doc, jump, me } = context;
  if (item.kind === "rule") return h("hr", {});
  if (item.kind === "heading") {
    const progress = doc.tasks.find((t) => t.name === item.body);
    return h(`h${Math.min(6, Math.max(2, item.level + 1))}`, { class: `heading level${item.level}`, "data-item": item.key, tabindex: "-1" }, rich(item.pieces), progress ? h("span", { class: "soft" }, ` ${progress.done} of ${progress.total} done`) : null);
  }
  if (item.kind === "hidden") return h("p", { class: "hidden-text", "data-item": item.key }, h("b", {}, "Hidden in the file: "), item.body.replace(/^<!--\s*|\s*-->$/g, ""));
  if (["table", "code"].includes(item.kind)) return h("pre", { "data-item": item.key, tabindex: "0" }, item.body);
  if (["label", "about", "clarification"].includes(item.kind)) return h("p", { class: item.kind, "data-item": item.key }, rich(item.pieces, [], jump));
  const editKey = `edit:${f}:${name}:${item.key}`, editing = state.local.editing === editKey, differ = `differ:${editKey}`;
  const change = () => { state.local.editing = editKey; state.drafts[editKey] ??= item.body; refresh(true).then(() => document.querySelector(`[data-key="${CSS.escape(editKey)}"]`)?.focus()); };
  const close = () => { state.local.editing = ""; forget(editKey); refresh(true); };
  const label = item.kind === "story" ? item.id.replace("US", "Story ") : item.id || KINDS[item.kind] || "";
  const side = h("div", { class: "side" }, item.waits_for ? tag(`Waits for ${you(item.waits_for, me)}`, "bad") : itemTag(item.state),
    !editing && !open && h("div", { class: "tools" },
      item.state === "not agreed" ? quiet(item.record ? "Go on talking" : "Talk it through", () => go("read", { p: p.path, f, d: name, item: item.key, open: item.key })) : item.state === "agreed" ? quiet("Why it says this", () => go("read", { p: p.path, f, d: name, item: item.key, open: item.key })) : null,
      quiet("Change", change, { "aria-label": `Change ${item.id || "this line"}` })));
  const body = editing ? editor(editKey, item, context, close) : [
    h("p", { class: item.kind === "story" ? "storyline" : "" }, item.kind === "task" && h("input", { type: "checkbox", checked: item.done, "aria-label": `${item.id} is done`, onchange: (e) => act(() => ask("tick", { project: p.path, feature: f, key: item.key, done: e.target.checked })) }), rich(item.pieces, item.findings, jump)),
    item.new && h("details", { class: "was", "data-id": `was:${editKey}` }, h("summary", {}, item.old ? `${item.writer} changed this since you read it` : `${item.writer} added this since you read it`), item.old && h("p", {}, "Before: ", item.old)),
    item.findings.map((finding) => h("div", { class: "finding" }, h("p", {}, h("b", {}, `"${finding.phrase}": `), finding.why), h("ul", {}, finding.readings.slice(0, 2).map((r) => h("li", {}, `It could mean: ${r}`))),
      name === "spec.md" && h("a", { class: "small", href: link("questions", { p: p.path, f, q: finding.id }) }, "Settle it"))),
    open && talkBox(context, item.key),
    !open && item.state !== "not agreed" && context.p.members.length > 1 && h("details", { class: "differ", "data-id": differ }, h("summary", {}, "I read this differently"), h("div", { class: "form" }, h("label", {}, `How do you read it? ${item.writer === me ? "The line is open again after that." : `${item.writer} gets this in the inbox.`}`, field(differ, { rows: 2 })),
      h("div", { class: "row" }, button("Send", async () => { if (await act(() => ask("read_differently", { project: p.path, feature: f, name, key: item.key, text: typed(differ) }), "Sent. The line is open again.")) forget(differ); }, "go")))),
  ];
  return h("div", { class: `item ${item.kind} ${item.new ? "new" : ""} ${open ? "open" : ""}`, "data-item": item.key, tabindex: "-1" }, h("code", { title: item.writer ? `Written by ${item.writer}` : "" }, label), h("div", {}, body), side);
}

function editor(key, item, { p, f, name }, close) {
  const hints = h("div", { class: "hints", "aria-live": "polite" });
  let timer;
  const look = (text) => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const found = text.trim() ? await ask("check_words", { project: p.path, text, requirement: ["requirement", "task", "plan"].includes(item.kind) }).catch(() => []) : [];
      hints.replaceChildren(...found.map((one) => h("p", { class: "note" }, `"${one.phrase}" can be read in two ways. ${one.why}`)), ...(text.trim() ? [] : [h("p", { class: "note" }, "An empty text deletes this line. The agent then says what it would no longer build.")]));
    }, 250);
  };
  look(typed(key, item.body));
  return h("div", { class: "form" }, h("label", {}, "Change it in any words. When you save, the agent says what it would build now.", field(key, { rows: 3, onchanged: look }, item.body)), hints,
    h("div", { class: "row" }, button("Save and talk it through", async () => {
      const made = await act(() => askSure("edit", { project: p.path, feature: f, name, key: item.key, old: item.body, new: typed(key, item.body) }));
      if (made) { state.local.editing = ""; forget(key); go("read", { p: p.path, f, d: name, item: item.key, open: item.key }); }
    }, "go"), button("Cancel", close)));
}

function clashCard(clash, { p, f }) {
  const key = `clash:${clash.id}`;
  const strip = (text) => text.replace(/^\s*[-*]\s+(\[[ xX]\]\s+)?(\*\*[A-Z]+-\d+\*\*:\s*)?/, "") || "(deleted)";
  return h("section", { class: "card alert" }, h("h2", {}, "Two versions of one line"), h("p", {}, `${clash.versions.map((v) => v.by).join(" and ")} changed it at the same time. Nothing is lost. The last agreed words stay until you choose.`),
    h("p", { class: "soft" }, `Last agreed: ${strip(clash.base)}`),
    h("div", { class: "two" }, clash.versions.map((v, n) => h("div", {}, h("h3", {}, v.by), h("p", {}, strip(v.text)), button(`Take ${v.by}'s version`, () => act(() => ask("clash", { project: p.path, feature: f, clash: clash.id, choice: n }), "Chosen. The other version stays in the history."))))),
    h("details", { "data-id": key }, h("summary", {}, "Write it in your own words"), h("div", { class: "form" }, h("label", {}, "Your wording", field(key, { rows: 2 })), button("Use my words", () => act(() => ask("clash", { project: p.path, feature: f, clash: clash.id, choice: "own", own: typed(key) })), "go"))));
}

/* The conversation about one line */

/** Read a conversation, or start it when the line was changed outside the app. */
async function loadTalk({ p, f, name }, key, record) {
  try {
    const talk = record ? await ask("talk", { project: p.path, feature: f, record }) : null;
    if (talk && !(talk.state === "not agreed" && !talk.turn && !talk.waiting && !talk.thinking && !talk.messages.some((m) => m.role === "agent"))) return talk;
    const started = await ask("open_talk", { project: p.path, feature: f, name, key });
    return await ask("talk", { project: p.path, feature: f, record: started.record });
  } catch (error) {
    if (!(error instanceof Trouble)) throw error;
    return { trouble: error.message };
  }
}

function talkBox(context, key) {
  const box = h("div", { class: "talk", "data-talk": key });
  if (!context.talk || context.talk.trouble) box.append(h("p", { class: "note" }, context.talk?.trouble || "There is no conversation about this line."));
  else drawTalk(box, context.talk, context, key);
  return box;
}

function message(m, me, useWord) {
  const mine = m.role === "person" && m.who === me, agent = m.role === "agent" || m.role === "readback";
  if (m.role === "note") return h("p", { class: "system" }, `${m.who}: ${m.text}`);
  return h("div", { class: `msg ${agent ? "ag" : mine ? "me" : "mate"} ${m.role === "readback" ? "rb" : ""}` },
    h("p", { class: "who" }, m.role === "readback" ? `${m.who}, in a new session that saw only the agreed words` : mine ? "You" : m.who, h("time", {}, when(m.at))),
    m.contradiction && h("div", { class: "two" }, h("div", {}, h("h3", {}, "Earlier"), h("p", {}, m.contradiction.earlier)), h("div", {}, h("h3", {}, "Now"), h("p", {}, m.contradiction.now))),
    m.text && h("p", {}, m.text), m.example && h("p", { class: "example" }, h("b", {}, "Example: "), m.example), m.differs && h("p", {}, h("b", {}, m.role === "readback" ? "The difference: " : "What is different: "), m.differs), m.leaves_out && h("p", {}, h("b", {}, "Left open: "), m.leaves_out),
    m.serves && h("p", { class: "soft" }, `${m.serves} ${m.fits || ""}`),
    (m.terms || []).map((t) => h("div", { class: "term" }, h("p", {}, h("b", {}, `${t.word}: `), t.meaning), useWord && quiet("Use this word", () => useWord(t.word)))),
    (m.directions || []).length > 0 && h("div", { class: "three" }, m.directions.map((d) => h("div", {}, h("h3", {}, d.name), h("p", {}, d.gives), h("p", { class: "soft" }, `It costs: ${d.costs}`)))),
    m.to && h("p", { class: "soft" }, `A question to ${m.to}`), m.still_open && h("p", { class: "note" }, `Still open after 5 questions: ${m.still_open}`), m.question && h("p", { class: "question" }, m.question));
}

function drawTalk(box, talk, context, key) {
  const { p, f, name, me } = context, id = talk.id, base = { project: p.path, feature: f, record: id };
  const turn = talk.turn || {}, done = talk.state === "agreed" || talk.state === "same", answerKey = `say:${id}`, mateKey = `mate:${id}`, keepKey = `keep:${id}`;
  const send = async (text) => { if (await act(() => askSure("say", { ...base, text }))) forget(answerKey); };
  const waitsOther = talk.question_to && talk.question_to !== me;
  const deleted = !talk.wording && turn.deleted;
  const exact = talk.wording || (deleted ? "" : talk.words);
  const log = h("section", { class: "log", "aria-label": "Conversation" }, talk.messages.map((m) => message(m, me, !done && ((word) => act(() => ask("use_word", { ...base, word }))))),
    talk.thinking && h("p", { class: "thinking", role: "status" }, talk.thinking === "reading back" ? "A new session is reading only the agreed words" : "The agent is reading your words"),
    talk.waiting && !talk.thinking && h("div", { class: "notice", role: "alert" }, h("p", {}, talk.waiting), button("Try again", () => act(() => ask("try_again", base)))),
    !done && !talk.thinking && !waitsOther && h("div", { class: "form say" },
      (turn.suggestions || []).length > 0 && h("div", { class: "pick", role: "group", "aria-label": "Suggested answers" }, turn.suggestions.map((s) => button(s, () => send(s)))),
      h("label", {}, talk.question_to === me ? `${talk.asked_by} asks you. Answer in your own words` : turn.question ? "Or answer in your own words" : "Something is not right? Say it in any words", field(answerKey, { rows: 2, placeholder: "Any words will do" })),
      h("div", { class: "row" }, button("Send", () => send(typed(answerKey)), turn.question || talk.question_to === me ? "go" : ""), h("small", {}, "Ctrl+Enter sends"))),
    waitsOther && h("p", { class: "note" }, `This line waits for an answer from ${talk.question_to}.`));
  const panel = h("aside", { class: "agree", "aria-label": "What is agreed" }, h("h3", {}, done ? (talk.state === "same" ? "Same meaning" : "Agreed") : "What we agree on so far"),
    talk.before && h("p", { class: "soft" }, h("b", {}, "Before: "), talk.before),
    h("div", { class: `wording ${done ? "done" : ""}` }, deleted ? h("p", {}, h("del", {}, talk.before), " This line goes away.") : h("p", {}, done ? exact : changedWords(talk.marked)), talk.example && h("p", { class: "example" }, h("b", {}, "Example: "), talk.example)),
    !done && turn.question && h("p", { class: "note" }, h("b", {}, "Open: "), turn.question), !done && turn.still_open && h("p", { class: "note" }, h("b", {}, "Still open: "), turn.still_open),
    !done && !turn.question && talk.turn && !talk.thinking && !waitsOther && h("div", {}, h("button", { type: "button", class: "btn go wide", onclick: () => act(() => ask("agree", { ...base, wording: talk.wording, example: talk.example })) }, deleted ? "Yes, take this line out" : "I agree to these exact words"),
      !deleted && h("p", { class: "soft" }, "Then a new session reads only these words and says what it would build. The line is agreed when both match.")),
    talk.agreements.length > 0 && done && h("p", { class: "soft" }, `${talk.agreements.at(-1).by} agreed on ${when(talk.agreements.at(-1).at)}. Read back by ${talk.agreements.at(-1).agent || "an agent"}.`),
    !done && !deleted && talk.words && h("details", { "data-id": keepKey }, h("summary", {}, "I want to keep my words"), h("div", { class: "form" }, h("label", {}, "Give one example, so that the next reader knows what you mean", field(keepKey, { rows: 2 })), button("Keep them with this example", async () => { if (await act(() => ask("keep_words", { ...base, example: typed(keepKey) }))) forget(keepKey); }))),
    !done && talk.members.length > 0 && !talk.question_to && h("details", { "data-id": mateKey }, h("summary", {}, "Ask a teammate"), h("div", { class: "form" }, h("label", {}, "Who", h("select", { "aria-label": "Who", "data-key": `${mateKey}:who`, onchange: (e) => { state.drafts[`${mateKey}:who`] = e.target.value; } }, talk.members.map((m) => h("option", { value: m, selected: typed(`${mateKey}:who`) === m }, m)))),
      h("label", {}, "Your question", field(mateKey, { rows: 2 }, turn.question)), button("Ask", async () => { if (await act(() => ask("ask_teammate", { ...base, to: typed(`${mateKey}:who`, talk.members[0]), text: typed(mateKey, turn.question) }), "The question is in their inbox")) forget(mateKey); }))),
    h("div", { class: "row" }, talk.edits.length > 0 && !talk.thinking && quiet("Undo the last change", async () => { if (await act(() => ask("undo", base), "The earlier words are back")) go("read", { p: p.path, f, d: name, item: key }); }), quiet("Close", () => go("read", { p: p.path, f, d: name, item: key }))));
  box.replaceChildren(log, panel);
}

/* Questions */

async function viewQuestions() {
  const p = project(), f = feature(p);
  if (!f) return noFeature();
  const base = { project: p.path, feature: f }, data = await ask("questions", base), title = p.features.find((x) => x.id === f).title;
  const head = [pickers("questions", true, quiet("Let the agent look too", async () => { const r = await act(() => ask("look_closer", base)); if (r) toast(r.found ? `The agent found ${count(r.found, "more place")}` : "The agent found nothing more"); })), h("h1", {}, `Questions about ${title}`)];
  const decided = data.decided.length > 0 && h("section", { class: "card" }, h("h2", {}, "What you decided"), h("ul", { class: "todo" }, data.decided.map((d) => h("li", {}, h("div", { class: "pad" }, h("h3", {}, `${d.item}: ${d.answer}`), h("span", {}, d.new || "The line goes away."), " ", h("a", { href: link("read", { p: p.path, f, d: "spec.md", item: d.item.toLowerCase() }) }, "Look at it or change it"))))));
  if (!data.questions.length) {
    return [head, data.later ? empty(`That was 5. ${count(data.later, "question")} left`, "Take a break, or go on now. Everything so far is saved.", button("Go on", () => act(() => ask("new_sitting", base)), "go")) :
      empty("Nothing is unclear any more", "No requirement has words that the check can read in two ways. The check can miss some.", h("a", { class: "btn go", href: link("approve", { p: p.path, f }) }, "Go to approval")), decided];
  }
  const question = data.questions.find((q) => q.id === state.route.q) || data.questions[0], total = data.answered + data.questions.length;
  const doc = await ask("document", { ...base, name: "spec.md" }), item = doc.items.find((i) => i.key === question.item);
  const pickKey = `q:${question.id}`, ownKey = `own:${question.id}`, pick = state.local[pickKey] ?? String(question.suggested);
  const choice = ["own", "fine", "not sure"].includes(pick) ? pick : Number(pick);
  const own = typed(ownKey, item.body);
  let shown = null;
  if (!(choice === "own" && !own.trim())) shown = await ask("preview_answer", { ...base, question: question.id, choice, own }).catch(() => null);
  const ticked = state.local[`o:${question.id}`] || (shown?.others || []).map((o) => o.key);
  const option = (value, text, why) => h("label", { class: "opt" }, h("input", { type: "radio", name: "answer", value, checked: pick === String(value), onchange: () => { state.local[pickKey] = String(value); delete state.local[`o:${question.id}`]; refresh(true); } }), h("span", {}, h("b", {}, text), why && h("small", {}, why)));
  return [head, lead(`At most 5 in one sitting, the ones that most of the spec depends on first.${data.later ? ` ${count(data.later, "more question")} ${data.later === 1 ? "waits" : "wait"} after these.` : ""}`),
    h("div", { class: "progress", role: "img", "aria-label": `Question ${data.answered + 1} of ${total}` }, Array.from({ length: total }, (_, n) => h("i", { class: n < data.answered ? "d" : n === data.answered ? "c" : "" }))),
    h("section", { class: "card" }, h("p", { class: "line" }, h("code", {}, question.item_id), " ", h("span", {}, rich(item.pieces, [question]))), h("h2", {}, `"${question.phrase}"`), h("p", {}, question.why, " ", h("small", {}, `Found by: ${question.found_by}.`)),
      h("div", { class: "two" }, question.readings.slice(0, 3).map((r, n) => h("div", {}, h("h3", {}, `Somebody could build ${"ABC"[n]}`), h("p", {}, r)))),
      h("fieldset", {}, h("legend", {}, "What do you mean?"), question.answers.map((a, n) => option(n, n === question.suggested ? `${a.label} (suggested)` : a.label, a.why)), option("own", "My own wording", "The agent talks it through with you."), choice === "own" && h("div", { class: "form" }, h("label", {}, "Your wording", field(ownKey, { rows: 2 }, item.body))),
        option("not sure", "Not sure yet", "The suggested answer is used and marked as an assumption."), option("fine", "It is fine as it is", "The same question does not come back for these words.")),
      shown && choice !== "fine" && choice !== "own" && h("div", { class: "preview" }, h("h3", {}, "This is what changes"), h("p", { class: "line" }, shown.new ? changedWords(shown.marked) : h("del", {}, shown.old)), shown.others.length > 0 && h("div", {}, h("p", {}, h("b", {}, "The same words stand here too. Change them as well?")), shown.others.map((o) => h("label", { class: "check" }, h("input", { type: "checkbox", checked: ticked.includes(o.key), onchange: (e) => { state.local[`o:${question.id}`] = e.target.checked ? [...ticked, o.key] : ticked.filter((k) => k !== o.key); refresh(true); } }), h("span", {}, h("code", {}, o.id), " ", changedWords(o.marked))))),
        h("ul", { class: "soft" }, shown.adds.map((a) => h("li", {}, a)))),
      h("div", { class: "row" }, button(choice === "own" ? "Save and talk it through" : "Save this answer", async () => {
        const after = await act(() => askSure("answer", { ...base, question: question.id, choice, own: typed(ownKey, item.body), others: ticked }), choice === "fine" ? "Kept as it is" : "Saved");
        if (after) { forget(ownKey); if (choice === "own") go("read", { p: p.path, f, d: "spec.md", item: question.item, open: question.item }); else if (state.route.q) go("questions", { p: p.path, f }); }
      }, "go"), h("a", { class: "link", href: link("read", { p: p.path, f, d: "spec.md", item: question.item }) }, "See it in the spec"))), decided];
}

/* Approving */

async function viewApprove() {
  const p = project(), f = feature(p);
  if (!f) return noFeature();
  const name = state.route.d || "spec.md", base = { project: p.path, feature: f, name };
  const data = await ask("approval", base), label = NAMES[name].toLowerCase(), title = p.features.find((x) => x.id === f).title;
  const head = [pickers("approve", true), h("h1", {}, `Approve ${title}`), h("div", { class: "tabs", role: "group", "aria-label": "Document" }, data.documents.map((d) => h("button", { "aria-pressed": String(d.name === name), onclick: () => go("approve", { p: p.path, f, d: d.name }) }, NAMES[d.name], docTag(d.state))))];
  if (data.state === "missing") return [head, empty(`There is no ${label} yet`, `In Claude Code, ${name === "plan.md" ? "/speckit-plan" : name === "tasks.md" ? "/speckit-tasks" : "/speckit-specify"} writes it. It shows up here by itself.`)];
  const r = data.request;
  const where = { edit: (b) => link("read", { p: p.path, f, d: b.document, item: b.key, open: b.key }), questions: () => link("questions", { p: p.path, f }), clash: () => link("read", { p: p.path, f, d: name }), jira: () => link("jira", { p: p.path, f }), order: (b) => link("approve", { p: p.path, f, d: b.document }) };
  const approveButton = data.may_approve && h("div", { class: "decide" }, h("button", { type: "button", class: "btn go big", onclick: () => act(() => ask("approve", { ...base, version: data.version }), `The ${label} is approved`) }, `Approve these exact words`), h("p", { class: "soft" }, `Version ${data.short}. One click is enough. The approval stops counting when a word changes.`));
  return [head,
    data.state === "approved" ? h("section", { class: "card good" }, h("h2", {}, `The ${label} is approved`), h("p", {}, `${data.past.find((a) => a.counts && a.document === name)?.approved_by} said yes to version ${data.short}. An agent may ${name === "spec.md" ? "plan" : name === "plan.md" ? "write the tasks" : "build"} now.`)) :
      data.in_the_way.length ? h("section", { class: "card alert" }, h("h2", {}, "In the way"), h("ul", { class: "todo" }, data.in_the_way.map((b) => h("li", {}, h("a", { href: (where[b.kind] || where.clash)(b) }, h("div", {}, h("h3", {}, b.text), b.who && h("span", {}, `Waits on ${you(b.who, data.me)}.`)), h("span", { class: "arrow" }, "Settle it")))))) :
        r ? h("section", { class: "card" }, h("h2", {}, r.asked_by === data.me ? "You asked for a yes" : `${r.asked_by} asks for your yes`), h("p", {}, r.asked_by === data.me ? `Any of these can give it: ${data.members.filter((m) => m !== data.me).join(", ")}.` : `Read ${data.read.first_time ? "the document below" : "what changed below"}. Your yes covers the whole ${label}.`), approveButton, r.asked_by === data.me && button("Take the request back", () => act(() => ask("take_back", base), "The request is taken back"))) :
          h("section", { class: "card" }, h("h2", {}, "Nothing is in the way"), data.alone ? [h("p", {}, "You are the only one in this project, so you can approve it yourself."), approveButton] : [h("p", {}, `Ask the others. One yes from ${data.members.filter((m) => m !== data.me).join(" or ")} is enough.`), button("Ask for approval", () => act(() => ask("ask_for_approval", base), "The others have it in their inbox"), "go")]),
    (data.read.assumed.length > 0 || data.read.same_meaning.length > 0) && h("section", { class: "card" }, data.read.assumed.length > 0 && [h("h2", {}, "Assumed, not confirmed"), h("ul", {}, data.read.assumed.map((a) => h("li", {}, h("code", {}, a.id), " ", a.text)))], data.read.same_meaning.length > 0 && [h("h2", {}, "Corrected without a change of meaning"), h("ul", {}, data.read.same_meaning.map((s) => h("li", {}, h("code", {}, s.id), " ", s.words)))]),
    !data.read.first_time && data.state !== "approved" && h("section", { class: "card" }, h("h2", {}, `What changed since the last approval`), data.read.changed.length ? data.read.changed.map((c) => h("div", { class: "change" }, h("code", {}, c.id), h("p", {}, c.new ? changedWords(c.marked) : h("del", {}, c.old)))) : h("p", {}, "No requirement, scenario or task changed.")),
    h("details", { class: "card", "data-id": `text:${f}:${name}`, open: data.may_approve && data.read.first_time }, h("summary", {}, `Read the whole ${label}`), h("div", { class: "document plain" }, data.text.map((i) => i.kind === "heading" ? h(`h${Math.min(6, i.level + 2)}`, {}, rich(i.pieces)) : ["table", "code"].includes(i.kind) ? h("pre", {}, i.pieces.map((x) => x.t).join("")) : i.kind === "rule" ? null : h("p", {}, i.id && h("code", {}, i.id, " "), rich(i.pieces))))),
    data.past.length > 0 && h("section", { class: "card" }, h("h2", {}, "Past approvals"), h("table", {}, h("thead", {}, h("tr", {}, ["Document", "Version", "Approved by", "When", ""].map((t) => h("th", { scope: "col" }, t)))), h("tbody", {}, data.past.map((a) => h("tr", {}, h("td", {}, NAMES[a.document] || a.document), h("td", {}, h("code", {}, a.version)), h("td", {}, a.approved_by), h("td", {}, when(a.at)), h("td", {}, a.elsewhere ? tag("Made elsewhere") : a.counts ? tag("Counts", "ok") : tag("Older words"), " ", quiet("Check it", () => checkApproval(p, f, a.index)))))))),
  ];
}

async function checkApproval(p, f, index) {
  try {
    const found = await ask("check_approval", { project: p.path, feature: f, index });
    openDialog(h("div", {}, h("h2", { id: "dialog-title" }, found.matches ? "The words are the same" : "The words are different now"), h("p", {}, `${found.approved_by} approved version ${found.version} on ${when(found.at)}.`),
      found.elsewhere && h("p", { class: "note" }, "This approval was made in another project or written by hand, so it does not count here."), !found.approved_text && h("p", { class: "note" }, "The approved words are not in this copy of the repository."),
      h("div", { class: "scroll" }, found.differences.map((d) => h("p", { class: d.what === "approved" ? "was-line" : "now-line" }, h("b", {}, d.what === "approved" ? "Approved: " : "Now: "), d.text)), found.approved_text && h("details", {}, h("summary", {}, "The approved words"), h("pre", {}, found.approved_text))),
      h("div", { class: "row end" }, button("Close", () => $("dialog").close(), "go"))));
  } catch (error) { say("This did not work", error.message); }
}

/* History */

async function viewHistory() {
  const p = project(), f = feature(p);
  if (!f) return noFeature();
  const found = await ask("history", { project: p.path, feature: f });
  return [pickers("history", true), h("h1", {}, "History"), lead("Every change, agreement, answer and approval, with the time and who did it. It comes from the files in the repository, so the team sees the same."),
    found.length ? h("ol", { class: "timeline" }, found.map((one) => h("li", { class: one.kind.split(":")[0] }, h("time", {}, when(one.at)), h("p", {}, h("b", {}, one.who), ` ${one.what}`), one.detail && h("p", { class: "soft" }, one.detail)))) : empty("Nothing has happened yet", "The first change or approval shows up here.")];
}

/* Ideas */

async function viewIdea() {
  const p = project(), base = { project: p.path };
  if (state.route.i) return oneIdea(p, base, state.route.i);
  const ideas = await ask("ideas", base), key = `idea:${p.path}`;
  return [pickers("idea", false), h("h1", {}, "Say it in your own words"), lead("Type, paste or dictate. Wrong words are fine. The agent says what it understood, gives an example and asks one question at a time. Only you see this until you add it to the project."),
    h("section", { class: "card form" }, h("label", {}, "Your idea", field(key, { rows: 6, placeholder: "For example: people circle the block because nobody knows what is free..." })), h("div", { class: "row" }, button("Talk it through", async () => {
      const made = await act(() => askSure("start_idea", { ...base, text: typed(key) }));
      if (made) { forget(key); go("idea", { p: p.path, i: made.idea }); }
    }, "go"), h("small", {}, "To dictate on Windows, press the Windows key and H."))),
    ideas.length > 0 && [h("h2", {}, "Your ideas in this project"), h("section", { class: "card" }, h("ul", { class: "todo" }, ideas.map((i) => h("li", {}, h("a", { href: link("idea", { p: p.path, i: i.id }) }, h("div", {}, h("h3", {}, i.text), h("span", {}, `${when(i.at)}. ${count(i.points, "point")}, ${i.added} in the list.`)), i.added ? tag("Added", "ok") : tag("Private"))))))]];
}

const POINT = { understood: ["Understood", ""], guessed: ["Guessed", "bad"], "not understood": ["Not understood", "bad"], settled: ["Settled", ""] };

async function oneIdea(p, base, id) {
  const idea = await ask("idea", { ...base, idea: id }), on = { ...base, idea: id }, sayKey = `idea-say:${id}`;
  const send = async (text, about) => { if (await act(() => ask("say_idea", { ...on, text, about: about || "" }))) forget(sayKey, `fix:${about}`); };
  const yes = idea.points.filter((x) => x.confirmed), left = yes.filter((x) => !idea.added.includes(x.id)), checked = left.length > 0 && left.every((x) => x.read_back && !x.differs);
  const point = (x) => {
    const fixKey = `fix:${x.id}`, added = idea.added.includes(x.id);
    return h("div", { class: `point ${x.changed ? "new" : ""}` }, h("div", { class: "row sp" }, added ? tag("In the list", "ok") : x.confirmed ? tag("You said yes", "ok") : tag(...POINT[x.state]), x.changed && !x.confirmed && h("small", {}, "Just changed")),
      x.quote && h("p", { class: "quote" }, `"${x.quote}"`), h("p", { class: "line" }, x.odd_word.word ? rich([{ t: x.wording }], [{ phrase: x.odd_word.word }]) : x.wording), x.example && h("p", { class: "example" }, h("b", {}, "Example: "), x.example),
      x.odd_word.word && h("p", { class: "note" }, `"${x.odd_word.word}" does not fit here. Did you mean "${x.odd_word.likely}"?`), x.read_back && h("p", { class: x.differs ? "note" : "soft" }, h("b", {}, x.differs ? "A new session reads it differently: " : "A new session says: "), x.differs || x.read_back),
      !added && !idea.thinking && h("div", { class: "row" }, !x.confirmed && !x.odd_word.word && quiet("Yes, that is it", () => act(() => ask("mark_point", { ...on, point: x.id, answer: "yes" }))), h("details", { "data-id": fixKey }, h("summary", { class: "small" }, "Not quite"), h("div", { class: "form" }, h("label", {}, "What is wrong? Any words will do", field(fixKey, { rows: 2 })), button("Correct this point", () => send(typed(fixKey), x.id), "go"))), !x.confirmed && x.state !== "guessed" && quiet("I don't know", () => act(() => ask("mark_point", { ...on, point: x.id, answer: "unknown" })))));
  };
  return [h("a", { class: "back", href: link("idea", { p: p.path }) }, "All ideas"), h("h1", {}, "Your idea"), h("blockquote", {}, idea.text), idea.text_now !== idea.text && h("p", { class: "soft" }, h("b", {}, "With better words: "), idea.text_now),
    h("div", { class: "talk" }, h("section", { class: "log card", "aria-label": "Conversation" }, idea.messages.map((m) => message(m, p.me)), idea.thinking && h("p", { class: "thinking", role: "status" }, { thinking: "The agent is reading your words", "reading back": "A new session is reading only the final words" }[idea.thinking] || "The agent is looking for better words"),
      idea.waiting && !idea.thinking && h("div", { class: "notice", role: "alert" }, h("p", {}, idea.waiting), button("Try again", () => act(() => ask("again_idea", on)))),
      !idea.thinking && h("div", { class: "form say" }, idea.suggestions.length > 0 && h("div", { class: "pick", role: "group", "aria-label": "Suggested answers" }, idea.suggestions.map((s) => button(s, () => send(s)))), h("label", {}, idea.question ? "Or answer in your own words" : "Anything to add or correct? A new wish is fine too", field(sayKey, { rows: 2, placeholder: "Any words will do" })), h("div", { class: "row" }, button("Send", () => send(typed(sayKey)), idea.question ? "go" : ""), h("small", {}, "Ctrl+Enter sends")))),
    h("aside", { class: "agree card", "aria-label": "Points" }, h("h2", {}, idea.points.length ? `${yes.length} of ${count(idea.points.length, "point")} agreed` : "No points yet"), idea.points.map(point),
      left.length > 0 && !idea.thinking && (checked ? h("button", { type: "button", class: "btn go wide", onclick: async () => { const r = await act(() => ask("add_idea", on)); if (r) { toast(`${r.made.join(", ")} added to the list`); go("features", { p: p.path }); } } }, `Add ${count(left.length, "point")} to the project`) : h("button", { type: "button", class: "btn go wide", onclick: () => act(() => ask("check_idea", on)) }, "Let a new session read them back")),
      left.length > 0 && h("p", { class: "soft" }, checked ? "Now your team can see them, with your own words." : "A new session sees only the final words and says what it would build."), h("div", { class: "row" }, !idea.thinking && quiet("Find better words", () => act(() => ask("find_words", on))), quiet("Delete this idea", async () => { if (await confirmBox("Delete this idea?", "Points that are in the list stay there. The idea and its conversation are gone for good.", "Delete it")) { await act(() => ask("remove_idea", on)); go("idea", { p: p.path }); } })))),
    idea.better && betterWords(idea.better, { rewrite: (marked) => act(() => ask("rewrite_idea", { ...on, marked })), accept: () => act(() => ask("accept_rewrite", on)), problem: (text) => act(() => ask("find_words", { ...on, problem: text })), id })];
}

function betterWords(better, { rewrite, accept, problem, id }) {
  const key = `marked:${id}`, marked = state.local[key] || better.marked || [];
  return h("section", { class: "card" }, h("h2", {}, "Better words"), h("p", { class: "soft" }, "The expert words for what you describe, the ones that change the result most first. The method is pstack's reframe skill by Lauren Tan (MIT license)."),
    better.problems.length > 1 && problem && h("div", {}, h("h3", {}, "Which problem is it?"), h("div", { class: "three" }, better.problems.map((x) => h("div", {}, h("p", {}, h("b", {}, x.problem)), h("p", { class: "soft" }, `The sign: ${x.sign}`), quiet("It is this one", () => problem(x.problem)))))),
    h("table", {}, h("thead", {}, h("tr", {}, [rewrite ? "Fits" : "", "Word", "What it means", "With it you can ask for", "Source"].map((t) => h("th", { scope: "col" }, t)))), h("tbody", {}, better.terms.map((t) => h("tr", {}, h("td", {}, rewrite && h("input", { type: "checkbox", "aria-label": `${t.word} fits`, checked: marked.includes(t.word), onchange: (e) => { state.local[key] = e.target.checked ? [...marked, t.word] : marked.filter((w) => w !== t.word); refresh(true); } })), h("th", { scope: "row" }, t.word, t.names !== "not said" && h("small", {}, `You said: ${t.names}`)), h("td", {}, t.meaning), h("td", {}, t.lets_you_ask), h("td", {}, t.source ? h("a", { href: t.source, target: "_blank", rel: "noreferrer noopener" }, "Wikipedia") : h("small", {}, "Not checked")))))),
    h("div", { class: "two" }, h("div", {}, h("h3", {}, "Others solved something like it"), better.fields.map((x) => h("p", {}, h("b", {}, `${x.field}: `), x.carries_over, h("span", { class: "soft" }, ` But: ${x.stops}`)))), h("div", {}, h("h3", {}, "What your words leave out"), h("ul", {}, better.leaves_out.map((x) => h("li", {}, x))))),
    rewrite && h("div", { class: "row" }, button(`Write it again with ${count(marked.length, "word")}`, () => rewrite(marked), marked.length ? "go" : "", { disabled: !marked.length })),
    better.rewritten && h("div", { class: "preview" }, h("h3", {}, "Your idea with these words"), h("p", {}, better.rewritten), h("p", { class: "soft" }, "Your own words are kept. This replaces nothing until you accept it."), button("Use this text", accept, "go")));
}

/* Long lists */

async function viewList() {
  const p = project(), base = { project: p.path };
  if (state.route.l) return oneList(p, base, state.route.l);
  const lists = await ask("lists", base), nameKey = `list-name:${p.path}`, textKey = `list-text:${p.path}`, queryKey = `list-jira:${p.path}`;
  const bring = async (kind, part) => {
    const body = { ...base, name: typed(nameKey), text: typed(textKey), kind, part: part || 0 };
    const long = typed(textKey).split("\n").length;
    if (long > 500 && !part) { const parts = Math.ceil(long / 500); for (let n = 1; n <= parts; n += 1) { const r = await act(() => askSure("bring_in", { ...body, part: n })); if (!r) return; } forget(nameKey, textKey); return; }
    const made = await act(() => askSure("bring_in", body));
    if (made) { forget(nameKey, textKey); toast(`${count(made.total, "line")} read and saved`); go("list", { p: p.path, l: made.list }); }
  };
  const pickFile = (event) => {
    const file = event.target.files[0];
    if (!file) return;
    file.text().then((text) => { state.drafts[textKey] = text; state.drafts[nameKey] = typed(nameKey) || file.name; state.local.listKind = /\.csv$/i.test(file.name) ? "csv" : /\.(md|markdown)$/i.test(file.name) ? "markdown" : "text"; refresh(true); });
  };
  const jira = await ask("jira", base);
  return [pickers("list", false), h("h1", {}, "Bring in a long list"), lead("Up to 500 lines at a time. Every line is saved as it is, and each one ends in exactly one place that you can see."),
    h("section", { class: "card form" }, h("label", {}, "A name for this list", field(nameKey, { placeholder: "Workshop in January" })), h("label", {}, "The lines", field(textKey, { rows: 8, placeholder: "Paste them here, one wish in each line" })), h("div", { class: "row" }, button("Bring it in", () => bring(state.local.listKind || "text"), "go"), h("label", { class: "file" }, "Or take a text, Markdown or CSV file", h("input", { type: "file", accept: ".txt,.md,.markdown,.csv,text/plain", onchange: pickFile })))),
    jira.account.site && h("section", { class: "card form" }, h("label", {}, "Or bring in a Jira search (JQL)", field(queryKey, { placeholder: "project = PARK AND labels = wish" })), button("Search Jira", async () => { const made = await act(() => askSure("search_jira", { ...base, query: typed(queryKey) })); if (made) { forget(queryKey); go("list", { p: p.path, l: made.list }); } })),
    lists.length > 0 && [h("h2", {}, "Lists in this project"), h("section", { class: "card" }, h("ul", { class: "todo" }, lists.map((l) => h("li", {}, h("a", { href: link("list", { p: p.path, l: l.id }) }, h("div", {}, h("h3", {}, l.name), h("span", {}, `${count(l.total, "line")}, brought in by ${you(l.by, p.me)} on ${when(l.at)}`)), l.counts["not sorted yet"] ? tag(`${l.counts["not sorted yet"]} not sorted yet`, "bad") : tag("Sorted", "ok"))))))]];
}

const GROUP_CLASS = { kept: "a", "joined with another": "b", "already there": "c", later: "d", dropped: "e", "not a requirement": "f", "not sorted yet": "g" };

async function oneList(p, base, id) {
  const list = await ask("list", { ...base, list: id }), on = { ...base, list: id };
  const bar = h("div", { class: "bar", role: "img", "aria-label": Object.entries(list.counts).filter(([, n]) => n).map(([g, n]) => `${g}: ${n}`).join(", ") }, Object.entries(list.counts).flatMap(([g, n]) => Array.from({ length: n }, () => h("i", { class: GROUP_CLASS[g] }))));
  const question = list.questions[0], clearKey = `clear:${id}`, leave = state.local[clearKey] || [], outKey = `out:${question?.id}`, out = state.local[outKey] || [], qPick = state.local[`lq:${question?.id}`] ?? 0;
  return [h("a", { class: "back", href: link("list", { p: p.path }) }, "All lists"), h("h1", {}, list.name),
    h("section", { class: "card" }, h("div", { class: "row sp" }, h("h2", {}, `${count(list.total, "line")}, and each one is in one place`), list.thinking && h("p", { class: "thinking", role: "status" }, list.thinking === "sorting" ? "Sorting in small groups" : "A new session reads each line back")), bar, h("ul", { class: "key" }, Object.entries(list.counts).map(([g, n]) => h("li", {}, h("i", { class: GROUP_CLASS[g] }), h("b", {}, String(n)), ` ${g}`))), list.waiting && h("p", { class: "note" }, list.waiting)),
    list.news && h("section", { class: "notice" }, h("p", {}, h("b", {}, "This list came in again. "), `${count(list.news.new.length, "new line")}, ${list.news.changed.length} changed, ${list.news.removed.length} gone. Your earlier choices are kept.`)),
    list.pairs.length > 0 && h("section", { class: "card" }, h("h2", {}, `${count(list.pairs.length, "pair")} to look at`), h("p", { class: "soft" }, "Nothing is joined or dropped until you choose. This check can miss some."), list.pairs.slice(0, 3).map((pair) => h("div", { class: "pair" }, tag(pair.kind === "repeat" ? "Almost the same" : "Cannot both be true", pair.kind === "repeat" ? "" : "bad"),
      h("div", { class: "two" }, ["a", "b"].map((side) => h("div", {}, h("h3", {}, pair[side].number ? `Line ${pair[side].number}` : pair[side].draft), h("p", {}, pair[side].words)))),
      h("div", { class: "row" }, (pair.kind === "repeat" ? [["join", pair.b.number ? `Join them as line ${pair.a.number}` : "It is there already"], ["both", "Keep both"]] : [["a", pair.a.number ? `Line ${pair.a.number} counts` : `${pair.a.draft} counts`], ["b", pair.b.number ? `Line ${pair.b.number} counts` : `${pair.b.draft} counts`], ["both", "Both are right"]]).map(([value, text], n) => button(text, () => act(() => ask("choose_pair", { ...on, pair: pair.id, choice: value })), n === 0 ? "go" : "")))))),
    question && h("section", { class: "card" }, h("h2", {}, `"${question.phrase}" stands in ${count(question.lines.length, "line")}`), h("p", {}, question.why, ` ${count(list.unclear_lines, "line")} still unclear.`),
      h("fieldset", {}, h("legend", {}, "One answer for all of them"), question.answers.map((a, n) => h("label", { class: "opt" }, h("input", { type: "radio", name: "shared", checked: qPick === n, onchange: () => { state.local[`lq:${question.id}`] = n; refresh(true); } }), h("span", {}, h("b", {}, a.label), h("small", {}, a.why)))), h("label", { class: "opt" }, h("input", { type: "radio", name: "shared", checked: qPick === "fine", onchange: () => { state.local[`lq:${question.id}`] = "fine"; refresh(true); } }), h("span", {}, h("b", {}, "It is fine as it is")))),
      h("div", { class: "preview" }, h("h3", {}, "Every new wording"), question.lines.map((l) => h("label", { class: "check" }, h("input", { type: "checkbox", checked: !out.includes(l.draft), onchange: (e) => { state.local[outKey] = e.target.checked ? out.filter((x) => x !== l.draft) : [...out, l.draft]; refresh(true); } }), h("span", {}, h("code", {}, `Line ${l.number}`), " ", qPick === "fine" ? l.words : l.new[qPick])))),
      button(`Use it for ${count(question.lines.length - out.length, "line")}`, () => act(() => ask("answer_list", { ...on, question: question.id, choice: qPick, leave_out: out }), "Saved"), "go")),
    !question && list.later > 0 && empty(`That was 5. ${count(list.later, "question")} left`, "Everything so far is saved.", button("Go on", () => act(() => ask("list_sitting", on)), "go")),
    list.clear.length > 0 && h("section", { class: "card" }, h("h2", {}, `${count(list.clear.length, "line")} ${list.clear.length === 1 ? "is" : "are"} clear`), h("p", { class: "soft" }, "Read the exact words. With your yes, each one goes into the list of requirements, and a new session reads each one back."), list.clear.slice(0, 60).map((d) => h("label", { class: "check" }, h("input", { type: "checkbox", checked: !leave.includes(d.id), onchange: (e) => { state.local[clearKey] = e.target.checked ? leave.filter((x) => x !== d.id) : [...leave, d.id]; refresh(true); } }), h("span", {}, d.words, h("small", {}, `Line ${d.number}: ${d.raw.trim()}`)))),
      !list.thinking && h("div", { class: "row" }, ((ids) => [button(`Yes to these ${count(ids.length, "requirement")}`, () => act(() => ask("keep_lines", { ...on, drafts: ids })), "go", { disabled: !ids.length }), button("Later", () => act(() => ask("put_lines", { ...on, drafts: ids, where: "later" })), "", { disabled: !ids.length }), button("Drop", () => act(() => ask("put_lines", { ...on, drafts: ids, where: "dropped" })), "", { disabled: !ids.length })])(list.clear.filter((d) => !leave.includes(d.id)).map((d) => d.id)))),
    list.counts["not sorted yet"] === 0 && h("div", { class: "row" }, h("a", { class: "btn go", href: link("features", { p: p.path }) }, "Go to the requirements")),
    h("details", { class: "card", "data-id": `lines:${id}` }, h("summary", {}, "Where did each line go?"), h("table", {}, h("thead", {}, h("tr", {}, ["Line", "The original words", "Where it is"].map((t) => h("th", { scope: "col" }, t)))), h("tbody", {}, list.lines.map((l) => h("tr", {}, h("td", {}, String(l.number)), h("td", {}, l.raw || "(empty)", l.was && h("small", {}, `Before: ${l.was.raw}`)), h("td", {}, l.group, l.drafts.filter((d) => d.is).map((d) => ` (${/^R-/.test(d.is) ? d.is : "another line"})`).join(""), ["later", "dropped"].includes(l.group) && quiet("Take it back", () => act(() => ask("put_lines", { ...on, drafts: l.drafts.map((d) => d.id), where: "open" }))))))))),
    !list.sorted && !list.thinking && button("Sort the rest", () => act(() => ask("sort_list", on)), "go")];
}

/* Requirements and features */

async function viewFeatures() {
  const p = project(), base = { project: p.path }, [data, needs] = [await ask("features", base), await ask("requirements", base)];
  const picked = state.local.picked || [], pick = (id, on) => { state.local.picked = on ? [...picked, id] : picked.filter((x) => x !== id); refresh(true); };
  const titleKey = `spec-title:${p.path}`, briefKey = `brief:${p.path}`, needsBrief = !data.has_code && !data.brief.confirmed;
  const openTalk = state.route.open && state.route.d ? await productTalk(p, state.route.d, state.route.open) : null;
  const named = (id) => data.features.find((x) => x.id === id)?.name || id;
  const warn = (r) => { if (r?.broken?.length) toast(r.broken[0]); };
  return [pickers("features", false), h("h1", {}, "From requirements to features"), lead("Agreed requirements wait here until a feature needs them. Only the next feature becomes a full spec. The others stay short, so they don't go out of date."), openTalk,
    !needs.requirements.length && empty("There are no requirements yet", "They come from an idea that you talked through, or from a long list.", h("a", { class: "btn go", href: link("idea", { p: p.path }) }, "Say an idea"), h("a", { class: "btn", href: link("list", { p: p.path }) }, "Bring in a list")),
    (data.brief.there || needsBrief) && h("section", { class: "card" }, h("div", { class: "row sp" }, h("h2", {}, "The brief"), data.brief.there && (data.brief.confirmed ? tag(`Confirmed by ${you(data.brief.confirmed_by, p.me)}`, "ok") : tag("Not confirmed yet", "bad"))), data.brief.there ? [data.brief.parts.map((x) => h("div", { class: "change" }, h("h3", {}, x.title), h("p", {}, x.text, " ", itemTag(x.state)), productEdit(p, "brief.md", x.key, x.text, x.state))), !data.brief.confirmed && button("Yes, this is what we are building", () => act(() => ask("confirm_brief", base), "The brief is confirmed"), "go")] :
      h("div", { class: "form" }, h("label", {}, "This project has no code yet, so start here. For whom is it, what is the problem, how will you know that it works, and what is left out?", field(briefKey, { rows: 4 })), button("Make a one-page brief", async () => { if (await act(() => askSure("write_brief", { ...base, text: typed(briefKey) }))) forget(briefKey); }, "go"))),
    needs.requirements.length > 0 && h("section", { class: "card" }, h("div", { class: "row sp" }, h("h2", {}, `${count(needs.requirements.length, "requirement")}`), needs.thinking && h("p", { class: "thinking", role: "status" }, "Reading the code"), data.thinking && h("p", { class: "thinking", role: "status" }, "Dividing the list")),
      h("table", { class: "needs" }, h("thead", {}, h("tr", {}, ["", "ID", "Words", "Where it goes", ""].map((t) => h("th", { scope: "col" }, t)))), h("tbody", {}, needs.requirements.map((r) => h("tr", {}, h("td", {}, h("input", { type: "checkbox", "aria-label": `Pick ${r.id}`, checked: picked.includes(r.id), onchange: (e) => pick(r.id, e.target.checked) })), h("td", {}, h("code", {}, r.id)), h("td", {}, h("p", {}, rich(r.pieces), " ", r.state !== "agreed" && itemTag(r.state)), r.origins.length > 0 && h("small", {}, `From: "${r.origins[0].text.slice(0, 120)}"${r.origins.length > 1 ? ` and ${r.origins.length - 1} more` : ""}`), r.code && codeBox(p, r.code)), h("td", {}, r.everywhere ? "Every feature" : h("select", { "aria-label": `Feature of ${r.id}`, disabled: !data.features.length, onchange: async (e) => warn(await act(() => ask("move_requirement", { ...base, requirement: r.id, to: e.target.value }))) }, h("option", { value: "", selected: !r.feature }, "Not in a feature"), data.features.map((x) => h("option", { value: x.id, selected: r.feature === x.id }, x.name)))), h("td", {}, productEdit(p, "requirements.md", r.key, r.words, r.state)))))),
      h("div", { class: "row" }, needs.has_code && button(picked.length ? `Compare ${picked.length} with the code` : "Compare all with the code", () => act(() => ask("compare_code", { ...base, requirements: picked.length ? picked : needs.requirements.map((r) => r.id) }))), data.free.length > 0 && !needsBrief && button(`Divide ${data.free.length} into features`, () => act(() => ask("propose_features", base)), "go")),
      picked.length > 0 && h("div", { class: "preview form" }, h("h3", {}, `Start a spec with ${picked.join(", ")}`), h("label", {}, "A short name", field(titleKey, { placeholder: "Free visitor spots" })), button("Make a draft spec", async () => { const r = await act(() => ask("make_spec", { ...base, title: typed(titleKey), requirements: picked })); if (r) { forget(titleKey); state.local.picked = []; go("read", { p: p.path, f: r.feature, d: "spec.md" }); } }, "go")),
      data.everywhere.length > 0 && h("div", { class: "notice" }, h("p", {}, h("b", {}, "These belong to every feature. "), "Put them into the constitution instead of each spec. In Claude Code: /speckit-constitution"), h("ul", {}, data.everywhere.map((x) => h("li", {}, x.words))))),
    data.broken.map((text) => h("p", { class: "notice note" }, text)),
    data.features.length > 0 && h("ol", { class: "features" }, data.features.map((x, n) => h("li", { class: "card" }, h("div", { class: "row sp" }, h("h2", {}, `${n + 1}. ${x.name}`), x.started ? tag("Has a spec", "ok") : x.state === "not agreed" ? itemTag(x.state) : null), h("p", {}, x.result), h("p", { class: "soft" }, `${count(x.requirements.length, "requirement")}: ${x.requirements.join(", ")}. `, x.needs.length ? `Needs first: ${x.needs.map(named).join(", ")}.` : "Needs nothing first."),
      x.too_big && h("p", { class: "note" }, "This is more than 15 requirements. Split it, so that it can be built and tested alone."),
      h("div", { class: "row" }, x.started ? h("a", { class: "btn", href: link("read", { p: p.path, f: x.started, d: "spec.md" }) }, "Open the spec") : [button("Start this one", async () => { const r = await act(() => ask("start_feature", { ...base, feature: x.id })); if (r) go("read", { p: p.path, f: r.feature, d: "spec.md" }); }, n === data.features.findIndex((y) => !y.started) ? "go" : ""), x.requirements.length > 1 && quiet("Split", async () => { const r = await act(() => ask("halves", { ...base, feature: x.id })); if (r && await confirmBox(`Split "${x.name}"?`, `One half keeps ${r.halves[0].join(", ")}. The new one gets ${r.halves[1].join(", ")}. You can move single ones afterwards.`, "Split it")) warn(await act(() => ask("split_feature", { ...base, feature: x.id, second: r.halves[1], name: "" }))); })],
        quiet("Earlier", async () => warn(await act(() => ask("order_feature", { ...base, feature: x.id, place: n - 1 }))), { disabled: n === 0, "aria-label": `Move ${x.name} earlier` }), quiet("Later", async () => warn(await act(() => ask("order_feature", { ...base, feature: x.id, place: n + 1 }))), { disabled: n === data.features.length - 1, "aria-label": `Move ${x.name} later` }),
        !x.started && data.features.length > 1 && h("select", { "aria-label": `Join ${x.name} with`, onchange: async (e) => { const other = e.target.value; if (other) warn(await act(() => ask("join_features", { ...base, first: other, second: x.id }))); } }, h("option", { value: "" }, "Join with..."), data.features.filter((y) => y.id !== x.id && !y.started).map((y) => h("option", { value: y.id }, y.name)))), !x.started && renameBox(p, x))))];
}

function renameBox(p, x) {
  const a = `name:${x.id}`, b = `result:${x.id}`;
  return h("details", { "data-id": a }, h("summary", {}, "Change the name or the result"), h("div", { class: "form" }, h("label", {}, "Name", field(a, {}, x.name)), h("label", {}, "What somebody can do when it is built", field(b, { rows: 2 }, x.result)), button("Save and talk it through", async () => {
    const r = await act(() => ask("rename_feature", { project: p.path, feature: x.id, name: typed(a, x.name), result: typed(b, x.result) }));
    if (r) { forget(a, b); if (r.no_longer_fit.length) toast(`These may not fit any more: ${r.no_longer_fit.join(", ")}`); go("features", { p: p.path, d: "features.md", open: x.key }); }
  }, "go")));
}

/** Change a line of the requirements, the brief or the features. It opens the same conversation as a line of a spec. */
function productEdit(p, name, key, body, itemState) {
  const draft = `product:${name}:${key}`;
  if (itemState === "not agreed") return quiet("Go on talking", () => go("features", { p: p.path, d: name, open: key }));
  return h("details", { class: "inline-edit", "data-id": draft }, h("summary", {}, "Change"), h("div", { class: "form" }, h("label", {}, "Change it in any words", field(draft, { rows: 3 }, body)), button("Save and talk it through", async () => {
    const r = await act(() => askSure("edit", { project: p.path, feature: "product", name, key, old: body, new: typed(draft, body) }));
    if (r) { forget(draft); go("features", { p: p.path, d: name, open: key }); }
  }, "go")));
}

async function productTalk(p, name, key) {
  const doc = await ask("document", { project: p.path, feature: "product", name }).catch(() => null), item = doc?.items.find((i) => i.key === key) || doc?.gone.find((i) => i.key === key);
  if (!item || !item.state) return null;
  const context = { p, f: "product", name, me: p.me };
  context.talk = await loadTalk(context, key, item.record);
  const box = talkBox(context, key);
  return h("section", { class: "card open" }, h("h2", {}, `Talking about ${item.id || "this line"}`), box, h("a", { class: "small", href: link("features", { p: p.path }) }, "Close"));
}

const CODE = { new: ["New", ""], "already there": ["Already there", "ok"], "changes something": ["Changes something", "bad"], conflicts: ["Conflicts", "bad"], "can't tell": ["Can't tell", ""] };

function codeBox(p, view) {
  const code = view.code, base = { project: p.path, requirement: view.id };
  return h("details", { class: "code-result", "data-id": `code:${view.id}` }, h("summary", {}, tag(...CODE[code.result]), " ", code.check_again ? tag("Check again: the code changed", "bad") : null, " ", code.reason), code.waiting && h("p", { class: "note" }, code.waiting),
    code.places.map((x) => h("p", {}, h("code", {}, `${x.file}, line ${x.line}`), h("code", { class: "code-line" }, x.text))), !code.places.length && h("p", { class: "soft" }, `Looked in: ${code.looked_in.slice(0, 8).join(", ") || "nothing to read"}.`), code.not_read_count > 0 && h("p", { class: "soft" }, `Not read: ${count(code.not_read_count, "file")}, such as ${code.not_read.slice(0, 4).join(", ")}.`),
    code.unexplained && !code.odd && h("div", { class: "notice" }, h("p", {}, h("b", {}, "Nobody wrote down why. "), code.unexplained), h("div", { class: "row" }, [["keep", "Keep it"], ["change", "Change it"], ["mistake", "It is a mistake"]].map(([v, t]) => quiet(t, () => act(() => ask("settle_odd", { ...base, choice: v }))))),),
    view.parts.map((part) => { const key = `part:${view.id}:${part.key}`; return h("div", { class: "change" }, h("h3", {}, part.label), h("p", {}, part.text, " ", part.confirmed ? tag("Confirmed", "ok") : itemTag(part.state)), h("div", { class: "row" }, !part.confirmed && part.state !== "not agreed" && quiet("Yes, right", () => act(() => ask("confirm_part", { ...base, body: part.body }))), part.state === "not agreed" ? quiet("Go on talking", () => go("features", { p: p.path, d: "changes.md", open: part.key })) :
      h("details", { "data-id": key }, h("summary", { class: "small" }, "Correct it"), h("div", { class: "form" }, h("label", {}, "What is right?", field(key, { rows: 2 }, part.text)), button("Save and talk it through", async () => { const r = await act(() => ask("correct_part", { ...base, key: part.key, old: part.body, new: typed(key, part.text) })); if (r) { forget(key); go("features", { p: p.path, d: "changes.md", open: part.key }); } }, "go"))))); }));
}

/* Jira */

async function viewJira() {
  const p = project(), f = feature(p), base = { project: p.path, feature: f }, data = await ask("jira", base);
  const site = "jira-site", email = "jira-email", token = "jira-token", pullKey = `pull:${p.path}`, intoKey = `into:${p.path}`;
  if (!data.account.site) {
    return [pickers("jira", true), h("h1", {}, "Connect Jira"), lead("Each person connects with their own API token. It is kept in the key store of this computer, on Windows the Credential Manager, and never in a file of the project."),
      h("section", { class: "card form" }, h("label", {}, "The address of your site", field(site, { placeholder: "https://your-team.atlassian.net" })), h("label", {}, "The email of your Atlassian account", field(email, { type: "email", autocomplete: "off" })), h("label", {}, "Your API token", h("input", { type: "password", id: token, autocomplete: "off" })), h("p", { class: "soft" }, "Make a token at id.atlassian.com, under Security, API tokens. Give it an end date."),
        button("Connect", async () => { const box = $(token), secret = box.value; const r = await act(() => ask("connect_jira", { project: p.path, site: typed(site), email: typed(email), token: secret })); if (r) { forget(site, email); toast(`Connected as ${r.name}`); } }, "go"))];
  }
  const plan = state.local.plan?.f === f ? state.local.plan : null;
  const both = data.open.filter((d) => d.kind === "line"), which = data.open.filter((d) => d.kind === "which story");
  return [pickers("jira", true), h("h1", {}, "Jira and the approved spec"), lead("The spec in GitHub holds the approved words. Jira gets a readable copy, and keeps its own status, sprint and assignee. Nothing is written before you have seen it."),
    which.map((d) => h("section", { class: "card alert" }, h("h2", {}, d.label), h("p", {}, `It was "${d.base}".`), h("div", { class: "row" }, d.choices.map((c) => button(c.title, () => act(() => ask("settle_jira", { ...base, difference: d.id, choice: c.id })))), button("That story is gone", () => act(() => ask("settle_jira", { ...base, difference: d.id, choice: "none" })))))),
    both.map((d) => { const own = `jown:${d.id}`; return h("section", { class: "card alert" }, h("div", { class: "row sp" }, h("h2", {}, d.label), tag(d.both ? "Both sides changed" : "Changed in Jira", "bad")), h("div", { class: "three" }, h("div", {}, h("h3", {}, "Last agreed"), h("p", {}, d.base || "(nothing)")), h("div", {}, h("h3", {}, "Jira now"), h("p", {}, d.jira ? changedWords(d.marked) : "(deleted)")), h("div", {}, h("h3", {}, "The spec now"), h("p", {}, d.spec ? changedWords(d.marked_spec) : "(nothing)"))),
      h("div", { class: "row" }, button("Take Jira's words", () => act(() => ask("settle_jira", { ...base, difference: d.id, choice: "jira" }), "Saved. A new session reads the words back.")), button("Keep the spec's words", () => act(() => ask("settle_jira", { ...base, difference: d.id, choice: "spec" }), "Kept. They go to Jira with the next send."))), h("details", { "data-id": own }, h("summary", {}, "Write it in your own words"), h("div", { class: "form" }, h("label", {}, "Your wording", field(own, { rows: 2 }, d.spec || d.jira)), button("Use my words", () => act(() => ask("settle_jira", { ...base, difference: d.id, choice: "own", own: typed(own, d.spec || d.jira) })), "go")))); }),
    f && h("section", { class: "card" }, h("h2", {}, data.items.length ? "Linked items" : "Not in Jira yet"), data.items.length > 0 && h("table", {}, h("tbody", {}, data.items.map((i) => h("tr", {}, h("td", {}, h("a", { href: i.link, target: "_blank", rel: "noreferrer noopener" }, i.key)), h("td", {}, i.title), h("td", {}, i.story === "epic" ? "Epic" : i.story === "single" ? "One item" : i.story.replace("US", "Story ")), h("td", {}, i.broken && [tag("Not in Jira any more", "bad"), " ", quiet("Take the link out", () => act(() => ask("unlink_jira", { ...base, key: i.key })))]))))),
      data.compared && h("p", { class: "soft" }, `Last compared ${when(data.compared)}.`), !data.approved && h("p", { class: "note" }, "Only approved words go to Jira, so the spec needs its approval before you can send it."),
      !data.items.length && h("label", { class: "narrow" }, "The Jira project for new items", field(intoKey, { placeholder: "PARK" }, data.project)),
      h("div", { class: "row" }, data.items.length > 0 && button("Compare now", async () => { const r = await act(() => ask("compare_jira", base)); if (r) toast(r.open ? `${count(r.open, "difference")} to settle` : "Nothing is different"); }), button("Show what would be sent", async () => { const into = typed(intoKey, data.project), r = await act(() => ask("preview_jira", { ...base, into })); if (r) { state.local.plan = { ...r, f, into }; refresh(true); if (!r.writes.length) toast("Nothing has changed, so nothing is sent"); } }, data.approved ? "go" : "", { disabled: !data.approved }))),
    plan && plan.writes.length > 0 && h("section", { class: "card" }, h("h2", {}, `This would be written: ${count(plan.writes.length, "item")}`), plan.writes.map((w) => h("div", { class: "write" }, h("h3", {}, w.do === "create" ? `A new ${w.kind} in ${plan.project}: ` : `${w.key}: `, w.title), w.title_before && w.title_before !== w.title && h("p", {}, "The title was: ", h("del", {}, w.title_before)), w.before.filter((l) => !w.after.includes(l)).map((l) => h("p", { class: "was-line" }, h("b", {}, "Goes: "), l.replaceAll("**", ""))), w.after.filter((l) => !w.before.includes(l)).map((l) => h("p", { class: "now-line" }, h("b", {}, "New: "), l.replaceAll("**", ""))), w.kept && h("details", {}, h("summary", {}, "Text in Jira that stays as it is"), h("pre", {}, w.kept)))),
      h("div", { class: "row" }, button(`Write it to Jira`, async () => { const r = await act(() => ask("send_jira", { ...base, mark: plan.mark, into: plan.into })); state.local.plan = null; if (r) { if (r.refused.length) say("Not everything was written", `Written: ${r.written.map((w) => w.key).join(", ") || "nothing"}. Refused: ${r.refused.map((w) => `${w.key} (${w.why})`).join(" ")}`); else toast(`${count(r.written.length, "item")} written`); } refresh(true); }, "go"), button("Not now", () => { state.local.plan = null; refresh(true); }))),
    h("section", { class: "card form" }, h("h2", {}, "Start a spec from a Jira item"), h("label", {}, "The key or the address of the item", field(pullKey, { placeholder: "PARK-12" })), button("Pull it", async () => { const r = await act(() => ask("pull_jira", { project: p.path, key: typed(pullKey) })); if (r) { forget(pullKey); go("read", { p: p.path, f: r.feature, d: "spec.md" }); } })),
    h("p", { class: "soft" }, `Connected to ${data.account.site} as ${data.account.name || data.account.email}. `, quiet("Disconnect", async () => { if (await confirmBox("Disconnect Jira?", "The token is taken out of the key store of this computer. The links in the project stay.", "Disconnect")) act(() => ask("disconnect_jira", { project: p.path }), "Disconnected"); }))];
}

/* Agents, words and the team */

async function viewAgents() {
  const p = project(), data = await ask("suggestions", { project: p.path });
  return [pickers("agents", false), h("h1", {}, "What agents suggest"), lead("A coding agent can read the specs and suggest changes through MCP. It has no way to approve, answer, agree or write to Jira."),
    data.suggestions.length ? data.suggestions.map((s) => h("section", { class: "card" }, h("div", { class: "row sp" }, h("h2", {}, `${s.item_id || "A line"} in ${s.feature_name}`), tag(`${s.agent} of ${you(s.by, p.me)}`)), h("p", {}, h("b", {}, "Why: "), s.reason), s.older_words && h("p", { class: "note" }, "The words changed after this suggestion was made, so it cannot be taken as it is."), h("div", { class: "preview" }, h("p", { class: "line" }, changedWords(s.marked))), h("div", { class: "row" }, button("Accept", () => act(() => ask("settle_suggestion", { project: p.path, feature: s.feature, suggestion: s.id, accept: true }), "Accepted. A new session reads the words back."), "go", { disabled: s.older_words }), button("Decline", () => act(() => ask("settle_suggestion", { project: p.path, feature: s.feature, suggestion: s.id, accept: false }), "Declined")), h("a", { class: "link", href: link("read", { p: p.path, f: s.feature, d: s.document, item: s.key }) }, "See it in the document")))) : empty("No suggestions wait", "They show up here when an agent makes one."),
    h("section", { class: "card" }, h("h2", {}, data.connected ? "Connected to this project" : "Connect Claude Code"), h("p", {}, data.connected ? "Claude Code can read and suggest here. Spec Kit asks for the approval state before plan, tasks and implement." : "Run this once in the folder of the project. It adds the MCP server, and the check before plan, tasks and implement:"), h("pre", {}, "spec-desk connect")),
    data.refused.length > 0 && h("section", { class: "card" }, h("h2", {}, "Refused"), h("ul", {}, data.refused.map((r) => h("li", {}, `${when(r.at)}: ${r.who} tried "${r.detail}"`))))];
}

async function viewWords() {
  const p = project(), list = await ask("words", { project: p.path }), newWord = `word:${p.path}`, newMeaning = `meaning:${p.path}`;
  const save = async (word, meaning, uses, keys) => {
    if (uses && !await confirmBox(`Change what "${word}" means?`, `${count(uses, "line")} ${uses === 1 ? "uses" : "use"} this word. ${uses === 1 ? "It has" : "Each of them has"} to be talked through again before anything is approved.`, "Change it")) return;
    const r = await act(() => ask("change_word", { project: p.path, word, meaning }), "Saved");
    if (r) forget(...keys);
  };
  return [pickers("words", false), h("h1", {}, "The words of this project"), lead("One word for one thing. Every conversation and every read-back uses this list. It is the file GLOSSARY.md in the project."),
    h("section", { class: "card form" }, h("div", { class: "two plain" }, h("label", {}, "A word", field(newWord, {})), h("label", {}, "What it means, in one sentence", field(newMeaning, {}))), button("Add it", () => save(typed(newWord), typed(newMeaning), 0, [newWord, newMeaning]), "go")),
    list.length ? h("section", { class: "card" }, h("table", {}, h("thead", {}, h("tr", {}, ["Word", "Meaning", "Used in", ""].map((t) => h("th", { scope: "col" }, t)))), h("tbody", {}, list.map((w) => { const key = `w:${p.path}:${w.word}`; return h("tr", {}, h("th", { scope: "row" }, w.word, w.also.length > 0 && h("small", {}, `You also say: ${w.also.join(", ")}`), w.avoid.length > 0 && h("small", {}, `Not: ${w.avoid.join(", ")}`)), h("td", {}, w.meaning || "No meaning yet"), h("td", {}, count(w.uses, "line")), h("td", {}, h("details", { class: "inline-edit", "data-id": key }, h("summary", {}, "Change"), h("div", { class: "form" }, h("label", {}, "New meaning", field(key, { rows: 2 }, w.meaning)), button("Save", () => save(w.word, typed(key, w.meaning), w.uses, [key]), "go"))))); })))) : empty("No words yet", "Add the words that your team uses in its own way.")];
}

async function viewTeam() {
  const p = project(), key = "new-project";
  const add = h("section", { class: "card form" }, h("h2", {}, "Add a project"), h("label", {}, "The folder of a Git repository on this computer", field(key, { placeholder: "C:\\work\\parking-app" })), button("Add it", async () => { const r = await act(() => ask("add_project", { folder: typed(key) }), "Added"); if (r) { forget(key); state.local.project = r.path; go("read", { p: r.path }); } }, "go"));
  if (!p) return [h("h1", {}, "Welcome to Spec Desk"), lead("Open the folder of a project that uses Spec Kit."), add];
  const gone = p.sharing.state === "gone";
  const data = gone ? null : await ask("team", { project: p.path });
  return [pickers("team", false), h("h1", {}, gone ? p.name : `The team of ${p.name}`), gone && h("p", { class: "note" }, p.sharing.message),
    data && [lead("Everybody who can write to the repository is on the team, with the same rights. The app has no accounts of its own. Your name comes from Git on this computer."),
      h("section", { class: "card" }, h("h2", {}, count(data.members.length, "person", "people")), h("ul", { class: "people" }, data.members.map((m) => h("li", {}, h("span", { class: "face", "aria-hidden": "true" }, m.slice(0, 1).toUpperCase()), h("span", {}, h("b", {}, m), m === data.me ? " (you)" : "", Object.entries(data.starters).some(([, who]) => who === m) && h("small", {}, `Started: ${Object.entries(data.starters).filter(([, who]) => who === m).map(([t]) => t).join(", ")}`))))), data.on_github > data.members.length && h("p", { class: "soft" }, `GitHub lists ${data.on_github} people who can write here. The others have not opened the project in Spec Desk yet.`)),
      h("section", { class: `card ${data.sharing.state === "paused" ? "alert" : ""}` }, h("h2", {}, "Sharing"), h("p", {}, data.sharing.message || "Looking for changes."), h("p", { class: "soft" }, data.remote ? `Changes travel through the branch "${data.branch}" on GitHub, every 30 seconds. Your own branch and your code stay as they are.` : "Add a remote on GitHub to share this project with others."),
        h("div", { class: "row" }, data.sharing.state === "paused" ? button("Go on with this branch", () => act(() => ask("go_on_with_branch", { project: p.path }), "Sharing goes on"), "go") : button("Look for changes now", () => act(() => ask("sync", { project: p.path }), "Looked just now"))))],
    add, h("p", { class: "soft" }, h("span", { class: "path" }, p.path), " ", quiet("Take it out of my list", async () => { if (await confirmBox("Take this project out of your list?", "Nothing in its folder changes. You can add it again at any time.", "Take it out")) { await act(() => ask("remove_project", { path: p.path })); state.local = {}; go("inbox"); } }))];
}

const VIEWS = { inbox: viewInbox, read: viewRead, questions: viewQuestions, approve: viewApprove, history: viewHistory, idea: viewIdea, list: viewList, features: viewFeatures, jira: viewJira, agents: viewAgents, words: viewWords, team: viewTeam };
