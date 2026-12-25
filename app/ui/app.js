"use strict";
const $ = (id) => document.getElementById(id);
const state = { lang: "ar", theme: "system", run: "", running: false, shown: 0, settings: {}, edited: false };
const dark = window.matchMedia("(prefers-color-scheme: dark)");

const t = (key, ...values) => values.reduce((text, value, n) => text.replace(`{${n}}`, value), STRINGS[key][state.lang === "en" ? 1 : 0]);

// Builds elements; text from tested programs is only ever set as text, never as markup.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

function toast(message) {
  $("toast").textContent = message;
  $("toast").hidden = !message;
  if (message) $("toast").scrollIntoView();
}

async function api(method, ...args) {
  const reply = await window.pywebview.api[method](...args);
  if (reply.ok) return reply.value;
  toast(reply.error);
  throw new Error(reply.error);
}

function applyLook() {
  const theme = state.theme === "system" ? (dark.matches ? "dark" : "light") : state.theme;
  document.documentElement.dataset.theme = theme;
  document.documentElement.lang = state.lang;
  document.documentElement.dir = state.lang === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-t]").forEach((node) => { node.textContent = t(node.dataset.t); });
  document.querySelectorAll("[data-tp]").forEach((node) => { node.placeholder = t(node.dataset.tp); });
  $("lang").textContent = state.lang === "ar" ? "English" : "عربي";
  $("theme").textContent = theme === "dark" ? "☀" : "☾";
  $("set-lang").value = state.lang;
  $("set-theme").value = state.theme;
  $("template").replaceChildren(...Object.entries(TEMPLATES).map(([key, [name]]) => el("option", { value: key }, name[state.lang === "en" ? 1 : 0])));
  $("filter").replaceChildren(...["", "FAIL", "BLOCKED", "WARN", "PASS"].map((key) => el("option", { value: key }, t(key || "all"))));
}

async function setLook(change) {
  Object.assign(state, change.language ? { lang: change.language } : { theme: change.theme });
  await api("change", change);
  applyLook();
  await refresh();
}

function show(page) {
  toast("");
  document.querySelectorAll("main > section").forEach((s) => { s.hidden = s.id !== `page-${page}`; });
  document.querySelectorAll("#nav button").forEach((b) => b.classList.toggle("on", b.dataset.page === page));
  if (page === "history") loadHistory();
  if (page === "tools") { loadTools(); loadKit(); }
}

function fillProjects() {
  $("projects").replaceChildren(el("option", { value: "" }, t("no_project")),
    ...state.settings.projects.map((p) => el("option", { value: p.name }, p.name)));
}

async function loadChecks() {
  const checks = await api("checks");
  const groups = [...new Set(checks.map((c) => c.group))];
  $("checks").replaceChildren(...groups.flatMap((group) => [el("h3", {}, group), el("div", { className: "grid" },
    ...checks.filter((c) => c.group === group).map((c) => {
      const box = el("input", { type: "checkbox", checked: !state.settings.skip.includes(c.key), value: c.key });
      box.addEventListener("change", async () => {
        const skip = [...$("checks").querySelectorAll("input:not(:checked)")].map((i) => i.value);
        state.settings = await api("change", { skip });
      });
      return el("label", { className: "tick" }, box, el("span", {}, c.title, el("small", {}, c.why)));
    }))]));
}

// ---------- scenarios ----------
// Text the user wrote is replaced only when they agree.
const mayReplace = () => !state.edited || !$("text").value.trim() || window.confirm(t("confirm_replace"));

async function loadText() {
  const path = $("scenarios").value;
  $("text").value = path.trim() ? await api("read_scenarios", path) : "";
  state.path = path;
  state.edited = false;
  $("mistakes").replaceChildren();
}

const isExample = () => state.example && $("scenarios").value === state.example[1];

async function saveText() {
  // The user's text is never written over an example: a new file is asked for.
  if (!$("scenarios").value.trim() || isExample()) $("scenarios").value = await api("pick", "save");
  if (!$("scenarios").value) return false;
  state.path = $("scenarios").value;
  const mistakes = await api("save_scenarios", $("scenarios").value, $("text").value);
  state.edited = false;
  $("mistakes").replaceChildren(...mistakes.map((m) => el("li", {}, m)));
  return mistakes.length === 0;
}

// ---------- running ----------
function setRunning(running) {
  state.running = running;
  $("run").disabled = running;
  $("stop").disabled = !running;
  for (const id of ["open-report", "export-pdf", "open-folder", "rerun"]) $(id).disabled = running || !state.run;
}

function resultCard(r) {
  return el("details", { className: `result ${r.status}`, open: r.status === "FAIL" },
    el("summary", {}, el("span", { className: "pill" }, t(r.status)), el("b", {}, r.title), el("span", { className: "muted" }, r.group)),
    el("p", {}, r.summary), r.details.length ? el("pre", {}, r.details.join("\n")) : null);
}

function showCounts(results) {
  $("counts").replaceChildren(...["PASS", "FAIL", "WARN", "BLOCKED"].map((status) =>
    el("div", { className: `stat ${status}` }, el("b", {}, String(results.filter((r) => r.status === status).length)), t(status))));
}

function filterResults() {
  const wanted = $("filter").value;
  $("results").querySelectorAll(".result").forEach((card) => { card.hidden = !!wanted && !card.classList.contains(wanted); });
}

function showRun(results) {
  $("results").replaceChildren(...results.map(resultCard));
  state.shown = results.length;
  showCounts(results);
  filterResults();
}

async function watch() {
  const live = await api("progress");
  live.results.slice(state.shown).forEach((r) => $("results").append(resultCard(r)));
  state.shown = live.results.length;
  showCounts(live.results);
  filterResults();
  $("bar").style.width = `${live.total ? (100 * live.done) / live.total : 0}%`;
  $("status").textContent = live.total ? t("running", live.done, live.total, live.title) : t("preparing");
  if (live.running) { setTimeout(watch, 300); return; }
  state.run = live.run;
  setRunning(false);
  $("status").textContent = live.error ? "" : t("finished");
  if (live.error) toast(live.error);
}

async function started() {
  state.run = "";
  showRun([]);
  setRunning(true);
  show("results");
  $("bar").style.width = "0";
  $("status").textContent = t("preparing");
  await watch();
}

// The buttons are locked at the press itself, so a second press cannot start a second run.
async function launch(begin) {
  if (state.running) return;
  toast("");
  setRunning(true);
  try {
    if (await begin()) { await started(); return; }
  } catch (problem) {
    toast(problem.message);
  }
  setRunning(false);
}

const run = () => launch(async () => {
  // The file is written only when the user changed the text here.
  if (state.edited && !(await saveText())) return false;
  await api("start", $("program").value, $("scenarios").value);
  return true;
});

const rerun = () => launch(async () => { await api("rerun_failed", state.run); return true; });

async function refresh() {
  fillProjects();
  await loadChecks();
  if (!$("page-history").hidden) await loadHistory();
  if (!$("page-tools").hidden) { await loadTools(); await loadKit(); }
  if (!state.running && state.run) await viewRun(state.run);
  else if (!state.running) { $("status").textContent = t("nothing"); showRun([]); }
}

function wire() {
  $("nav").addEventListener("click", (e) => { if (e.target.dataset.page) show(e.target.dataset.page); });
  $("toast").addEventListener("click", () => toast(""));
  $("lang").addEventListener("click", () => setLook({ language: state.lang === "ar" ? "en" : "ar" }));
  $("theme").addEventListener("click", () => setLook({ theme: document.documentElement.dataset.theme === "dark" ? "light" : "dark" }));
  $("set-lang").addEventListener("change", (e) => setLook({ language: e.target.value }));
  $("set-theme").addEventListener("change", (e) => setLook({ theme: e.target.value }));
  dark.addEventListener("change", applyLook);
  $("only").addEventListener("change", async (e) => { state.settings = await api("change", { only_scenarios: e.target.checked }); });
  const picks = { "pick-file": ["program", "file"], "pick-folder": ["program", "folder"], "pick-scenarios": ["scenarios", "file"] };
  for (const [button, [field, kind]] of Object.entries(picks)) {
    $(button).addEventListener("click", async () => {
      const chosen = await api("pick", kind);
      if (!chosen || (field === "scenarios" && !mayReplace())) return;
      $(field).value = chosen;
      if (field === "scenarios") await loadText();
    });
  }
  $("example").addEventListener("click", async () => {
    if (!mayReplace()) return;
    [$("program").value, $("scenarios").value] = state.example;
    await loadText();
  });
  $("load-text").addEventListener("click", () => { if (mayReplace()) loadText(); });
  $("save-text").addEventListener("click", async () => { if (await saveText()) toast(""); });
  $("text").addEventListener("input", () => { state.edited = true; });
  $("add-template").addEventListener("click", () => {
    state.edited = true;
    const piece = TEMPLATES[$("template").value][1][state.lang === "en" ? 1 : 0];
    $("text").value = $("text").value.trim() ? `${$("text").value.trimEnd()}\n\n${piece}\n` : `${piece}\n`;
  });
  $("scenarios").addEventListener("change", () => {
    if (mayReplace()) loadText();
    else $("scenarios").value = state.path || "";
  });
  $("run").addEventListener("click", run);
  $("stop").addEventListener("click", async () => { $("stop").disabled = true; $("status").textContent = t("stopping"); await api("stop"); });
  $("open-report").addEventListener("click", () => api("open_report", state.run));
  $("open-folder").addEventListener("click", () => api("open_folder", state.run));
  $("export-pdf").addEventListener("click", async () => { if (await api("export_pdf", state.run)) toast(""); });
  $("rerun").addEventListener("click", rerun);
  $("filter").addEventListener("change", filterResults);
  wirePages();
}

async function boot() {
  const first = await api("boot");
  Object.assign(state, { settings: first.settings, lang: first.settings.language, theme: first.settings.theme, example: first.example });
  $("only").checked = first.settings.only_scenarios;
  $("data").textContent = first.data;
  applyLook();
  wire();
  await refresh();
  document.body.dataset.ready = "yes";
}

window.addEventListener("pywebviewready", boot);
