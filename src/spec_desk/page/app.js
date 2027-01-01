"use strict";
/* The frame of the page: small helpers, requests, the router and the refresh. Views are in views.js.
   Every text is put in with textContent, so nothing from a document or an agent can run. */

const $ = (id) => document.getElementById(id);

/** Make an element. Attributes that start with "on" are listeners, and children can be text, elements or lists. */
function h(tag, attributes, ...children) {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes || {})) {
    if (value === false || value === null || value === undefined) continue;
    if (name.startsWith("on")) element.addEventListener(name.slice(2), value);
    else if (name === "class") element.className = value;
    else if (name === "value") element.value = value;
    else if (name === "checked" || name === "disabled" || name === "selected" || name === "open") element[name] = Boolean(value);
    else element.setAttribute(name, value === true ? "" : value);
  }
  const add = (child) => {
    if (Array.isArray(child)) child.forEach(add);
    else if (child !== null && child !== undefined && child !== false && child !== "") element.append(child);
  };
  children.forEach(add);
  return element;
}

const state = { start: null, route: { view: "inbox" }, mark: "", thinking: {}, drafts: {}, local: {}, busy: false, token: 0 };

/* Requests */

class Trouble extends Error {}

async function ask(name, body) {
  let response;
  try {
    response = await fetch(`/api/${name}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  } catch {
    throw new Trouble("Spec Desk is not running any more. Start it again with spec-desk. What you typed is still here.");
  }
  const answer = await response.json();
  if (response.ok) return answer.result;
  const trouble = new Trouble(answer.problem || "This did not work.");
  trouble.needsYes = answer.needs_yes === true;
  throw trouble;
}

/** Run one action of a person: one at a time, with a clear message when it fails. */
async function act(step, done) {
  if (state.busy) return undefined;
  state.busy = true;
  document.body.classList.add("busy");
  const buttons = [...document.querySelectorAll("#main button:not(:disabled)")];
  for (const one of buttons) one.disabled = true; // a second press would get lost, so it is not offered
  try {
    const result = await step();
    if (done) toast(done);
    await refresh(true);
    return result;
  } catch (error) {
    if (!(error instanceof Trouble)) throw error;
    await refresh(true).catch(() => {});
    say("This did not work", error.message);
    return undefined;
  } finally {
    state.busy = false;
    document.body.classList.remove("busy");
    for (const one of buttons) one.disabled = false;
  }
}

/** For text that may hold a secret: ask first, then send it again with a yes. */
async function askSure(name, body) {
  try {
    return await ask(name, body);
  } catch (error) {
    if (!error.needsYes) throw error;
    const yes = await confirmBox("Look at this first", error.message, "It is no secret, go on");
    if (!yes) throw new Trouble("Nothing was saved or sent.");
    return ask(name, { ...body, sure: true });
  }
}

/* Messages */

let toastTimer;
function toast(text) {
  const box = $("toast");
  box.textContent = text;
  box.classList.add("on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.remove("on"), 3200);
}

function openDialog(content) {
  const box = $("dialog");
  box.replaceChildren(content);
  if (!box.open) box.showModal();
}

function say(title, text) {
  openDialog(h("div", {}, h("h2", { id: "dialog-title" }, title), h("p", {}, text), h("div", { class: "row end" }, h("button", { class: "btn go", onclick: () => $("dialog").close() }, "OK"))));
}

function confirmBox(title, text, yes, extra) {
  return new Promise((resolve) => {
    const box = $("dialog");
    let answer = false;
    openDialog(h("div", {}, h("h2", { id: "dialog-title" }, title), h("p", {}, text), extra,
      h("div", { class: "row end" }, h("button", { class: "btn", onclick: () => box.close() }, "Cancel"),
        h("button", { class: "btn go", onclick: () => { answer = true; box.close(); } }, yes))));
    box.addEventListener("close", () => resolve(answer), { once: true });
  });
}

/* Text */

const NAMES = { "spec.md": "Spec", "plan.md": "Plan", "tasks.md": "Tasks", "requirements.md": "Requirements", "features.md": "Features", "brief.md": "Brief", "changes.md": "Changes" };
const STATE_NAMES = { "not approved": ["Not approved", ""], approved: ["Approved", "ok"], "changed since approval": ["Changed since approval", "bad"], "check again": ["Check again", "bad"], missing: ["Not written yet", ""] };
const ITEM_STATES = { "not agreed": ["Not agreed yet", "bad"], same: ["Same meaning", ""], agreed: ["Agreed", "ok"] };

function tag(text, kind) {
  return h("span", { class: `tag ${kind || ""}` }, h("span", { class: "dot", "aria-hidden": "true" }, kind === "ok" ? "\u2713" : kind === "bad" ? "!" : "\u00b7"), text);
}
const docTag = (name) => tag(...(STATE_NAMES[name] || [name, ""]));
const itemTag = (name) => (ITEM_STATES[name] ? tag(...ITEM_STATES[name]) : null);

/** Pieces of text from the server, with findings marked. Hidden text is shown as what it is. */
function rich(pieces, findings, onRef) {
  const phrases = (findings || []).map((f) => f.phrase).filter(Boolean);
  const marked = (text) => {
    for (const phrase of phrases) {
      const at = text.toLowerCase().indexOf(phrase.toLowerCase());
      if (at >= 0) return [...marked(text.slice(0, at)), h("mark", {}, text.slice(at, at + phrase.length)), ...marked(text.slice(at + phrase.length))];
    }
    return [text];
  };
  return (pieces || []).map((piece) => {
    if (piece.k === "bold") return h("b", {}, marked(piece.t));
    if (piece.k === "italic") return h("i", {}, marked(piece.t));
    if (piece.k === "code") return h("code", {}, piece.t);
    if (piece.k === "link") return h("span", { class: "address", title: piece.to }, `${piece.t} (${piece.to})`);
    if (piece.k === "hidden") return h("span", { class: "hidden-text" }, h("b", {}, piece.why === "comment" ? "Hidden comment: " : "Hidden: "), piece.t);
    if (piece.k === "ref" && onRef) return h("button", { class: "ref", onclick: () => onRef(piece.t) }, piece.t);
    return marked(piece.t);
  });
}

/** New words with the changed ones marked, and the ones that went away struck through. */
function changedWords(marked) {
  return (marked || []).map((piece) => (piece.k === "in" ? h("ins", {}, piece.t) : piece.k === "out" ? h("del", {}, piece.t) : piece.t));
}

function when(at) {
  if (!at) return "";
  const time = new Date(at);
  if (Number.isNaN(time.getTime())) return at;
  return time.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}
const count = (n, one, many) => `${n} ${n === 1 ? one : many || `${one}s`}`;
const you = (name, me) => (name === me ? "you" : name);

/* Fields that keep what was typed when the page refreshes */

function field(key, attributes, start) {
  const { rows, ...rest } = attributes;
  const element = h(rows ? "textarea" : "input", { ...rest, ...(rows ? { rows } : { type: rest.type || "text" }), "data-key": key });
  element.value = state.drafts[key] ?? start ?? "";
  element.addEventListener("input", () => { state.drafts[key] = element.value; if (attributes.onchanged) attributes.onchanged(element.value); });
  if (rows) {
    element.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) element.closest("form, .form")?.querySelector(".btn.go")?.click();
    });
  }
  return element;
}
const typed = (key, start) => state.drafts[key] ?? start ?? "";
const forget = (...keys) => keys.forEach((key) => delete state.drafts[key]);

/* The router: #/view?name=value */

function readRoute() {
  const [view, query] = location.hash.replace(/^#\/?/, "").split("?");
  return { view: VIEWS[view] ? view : "inbox", ...Object.fromEntries(new URLSearchParams(query || "")) };
}
function link(view, values) {
  const query = new URLSearchParams(Object.entries(values || {}).filter(([, v]) => v !== undefined && v !== "" && v !== null));
  return `#/${view}${[...query].length ? `?${query}` : ""}`;
}
function go(view, values) {
  const next = link(view, values);
  if (location.hash === next) refresh(true);
  else location.hash = next;
}

const project = () => state.start.projects.find((p) => p.path === state.route.p) || state.start.projects.find((p) => p.path === state.local.project) || state.start.projects[0];
const feature = (p) => state.route.f || (p?.features.some((f) => f.id === state.local.feature) ? state.local.feature : p?.features.at(-1)?.id) || "";

const NAV = [
  [null, [["inbox", "Inbox"]]],
  ["From an idea to a spec", [["idea", "New idea"], ["list", "Long list"], ["features", "Features"]]],
  ["One feature", [["read", "Read and edit"], ["questions", "Questions"], ["approve", "Approve"], ["jira", "Jira"], ["history", "History"]]],
  ["Around it", [["agents", "Agents"], ["words", "Word list"], ["team", "Team"]]],
];

function drawNav(counts) {
  const p = project();
  const values = { p: p?.path, f: p ? feature(p) : "" };
  const sharing = p?.sharing || {};
  const words = { shared: "Shared with the team", waiting: "Saved here, shared later", paused: "Sharing is paused", local: "On this computer only", "read-only": "You can only read", gone: "Folder not found" };
  $("nav").replaceChildren(
    h("a", { class: "brand", href: "#/inbox" }, h("img", { src: "/icon.svg", alt: "", width: 28, height: 28 }), "Spec Desk"),
    ...NAV.flatMap(([title, entries]) => [title && h("h2", {}, title), ...entries.map(([view, name]) => h("a", {
      href: view === "inbox" ? "#/inbox" : link(view, ["read", "questions", "approve", "jira", "history", "agents"].includes(view) ? values : { p: values.p }),
      "aria-current": state.route.view === view ? "page" : false,
    }, name, counts[view] ? h("i", { "aria-label": `${counts[view]} waiting` }, String(counts[view])) : null))]).filter(Boolean),
    h("div", { class: "foot" }, p ? [h("b", {}, p.me || "No name in Git yet"), h("span", { class: `share ${sharing.state || ""}`, title: sharing.message || "" }, words[sharing.state] || "")] : null, h("span", {}, `Agent: ${state.start.agent}`)),
  );
}

/** Pickers for the project and the feature, for the views that need one. */
function pickers(view, withFeature, more) {
  const p = project();
  const pick = (values) => { state.local.project = values.p; go(view, values); };
  return h("div", { class: "pickers" },
    state.start.projects.length > 1 && h("label", {}, "Project", h("select", { "aria-label": "Project", onchange: (e) => pick({ p: e.target.value }) }, state.start.projects.map((one) => h("option", { value: one.path, selected: one.path === p.path }, one.name)))),
    withFeature && p.features.length > 0 && h("label", {}, "Feature", h("select", { "aria-label": "Feature", onchange: (e) => { state.local.feature = e.target.value; go(view, { p: p.path, f: e.target.value }); } },
      p.features.map((one) => h("option", { value: one.id, selected: one.id === feature(p) }, one.title)))), more);
}

/* Drawing and refreshing */

async function refresh(force) {
  const mine = ++state.token;
  state.start = await ask("start");
  if (mine !== state.token) return;
  state.route = readRoute();
  const p = project();
  if (state.route.p) state.local.project = state.route.p;
  if (state.route.f) state.local.feature = state.route.f;
  if (!p && state.route.view !== "team") state.route = { view: "team" };
  const box = state.inbox = await ask("inbox");
  if (mine !== state.token) return;
  const counts = { inbox: box.mine.length };
  for (const entry of box.mine) {
    if (entry.project !== p?.path || (entry.feature !== feature(p) && entry.view !== "agents")) continue;
    counts[entry.view] = (counts[entry.view] || 0) + (entry.count || 1);
  }
  let content;
  try {
    content = await VIEWS[state.route.view]();
  } catch (error) {
    if (!(error instanceof Trouble)) throw error;
    content = [h("h1", {}, "This cannot be shown now"), h("p", {}, error.message), h("a", { class: "btn", href: "#/inbox" }, "Go to the inbox")];
  }
  if (mine !== state.token) return;
  const main = $("main");
  const active = document.activeElement?.dataset?.key;
  const place = active ? [document.activeElement.selectionStart, document.activeElement.selectionEnd] : null;
  const opened = new Set([...main.querySelectorAll("details[open][data-id]")].map((d) => d.dataset.id));
  const closed = new Set([...main.querySelectorAll("details:not([open])[data-id]")].map((d) => d.dataset.id));
  const top = window.scrollY;
  drawNav(counts);
  main.replaceChildren(...[content].flat(Infinity).filter(Boolean));
  for (const detail of main.querySelectorAll("details[data-id]")) {
    if (opened.has(detail.dataset.id)) detail.open = true;
    if (closed.has(detail.dataset.id)) detail.open = false;
  }
  if (active) {
    const again = main.querySelector(`[data-key="${CSS.escape(active)}"]`);
    again?.focus({ preventScroll: true });
    if (again?.setSelectionRange && place && place[0] !== null) try { again.setSelectionRange(...place); } catch { /* not every kind of field has a selection */ }
  }
  if (force) window.scrollTo({ top, behavior: "instant" });
}

async function pulse() {
  try {
    if (!state.busy && !document.hidden) {
      const now = await ask("pulse");
      state.thinking = now.thinking;
      if (now.mark !== state.mark) {
        const first = !state.mark;
        state.mark = now.mark;
        if (!first) await refresh(true);
      }
      document.body.classList.remove("offline");
    }
  } catch {
    document.body.classList.add("offline");
  }
  const thinking = Object.values(state.thinking).some((one) => Object.keys(one).length);
  setTimeout(pulse, thinking ? 600 : 1500);
}

window.addEventListener("hashchange", async () => {
  await refresh(false);
  const target = state.route.item && document.querySelector(`[data-item="${CSS.escape(state.route.item)}"]`);
  if (target) { target.scrollIntoView({ block: "start" }); target.focus({ preventScroll: true }); } else { window.scrollTo(0, 0); $("main").focus({ preventScroll: true }); }
});
window.addEventListener("DOMContentLoaded", async () => {
  await refresh(false);
  pulse();
});
