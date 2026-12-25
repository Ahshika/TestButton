"use strict";
// The history, tools and saved-project parts of the window.
const picked = new Set();

async function viewRun(id) {
  const run = await api("run_details", id);
  state.run = id;
  showRun(run.results.filter((r) => r.status !== "SKIP"));
  $("status").textContent = `${run.name} · ${run.started.replace("T", " ").slice(0, 16)}`;
  $("bar").style.width = "100%";
  setRunning(false);
}

function historyEntry(one) {
  const box = el("input", { type: "checkbox", checked: picked.has(one.id), ariaLabel: one.name });
  box.addEventListener("change", () => {
    if (box.checked) picked.add(one.id); else picked.delete(one.id);
    $("compare").disabled = picked.size !== 2;
  });
  const view = el("button", { onclick: async () => { await viewRun(one.id); show("results"); } }, t("open"));
  const remove = el("button", { className: "ghost", onclick: async () => {
    if (!window.confirm(t("confirm_delete"))) return;
    await api("delete_run", one.id);
    picked.delete(one.id);
    if (state.run === one.id) { state.run = ""; showRun([]); setRunning(false); }
    await loadHistory();
  } }, t("delete"));
  const counts = ["PASS", "FAIL", "WARN", "BLOCKED"].filter((s) => one.counts[s])
    .map((s) => el("span", { className: `pill ${s}` }, `${t(s)}: ${one.counts[s]}`));
  return el("div", { className: "card entry" }, box, el("div", { className: "grow" }, el("b", {}, one.name),
    el("div", { className: "muted" }, `${one.started.replace("T", " ").slice(0, 16)} · ${one.seconds}s`)), ...counts, view, remove);
}

async function loadHistory() {
  const runs = await api("history");
  for (const id of picked) if (!runs.some((r) => r.id === id)) picked.delete(id);
  $("compare").disabled = picked.size !== 2;
  $("compared").replaceChildren();
  $("history").replaceChildren(...(runs.length ? runs.map(historyEntry) : [el("p", { className: "muted" }, t("no_history"))]));
}

async function compareRuns() {
  const [older, newer] = [...picked].sort((a, b) => a.slice(-22).localeCompare(b.slice(-22)));
  const changes = await api("compare", older, newer);
  const pill = (status) => el("span", { className: `pill ${status || "BLOCKED"}` }, status ? t(status === "SKIP" ? "missing_test" : status) : t("missing_test"));
  $("compared").replaceChildren(el("div", { className: "card" }, ...(changes.length
    ? changes.map((c) => el("div", { className: "row" }, pill(c.before), "→", pill(c.after), el("span", {}, c.title)))
    : [el("p", { className: "muted" }, t("no_difference"))])));
}

async function loadTools() {
  const [list, devices] = await Promise.all([api("tool_list"), api("emulators")]);
  $("devices").replaceChildren(...(devices.length ? devices.map((name) => el("div", { className: "tile" }, el("b", { dir: "ltr" }, name),
    el("button", { onclick: () => api("start_emulator", name) }, t("start")))) : [el("p", { className: "muted" }, t("no_devices"))]));
  const kinds = [["simulator", "simulator"], ["tester", "tester"], ["language", "language_kind"]];
  $("tools").replaceChildren(...kinds.flatMap(([kind, title]) => [el("h3", {}, t(title)), el("div", { className: "grid" },
    ...list.filter((tool) => tool.kind === kind).map((tool) => el("div", { className: "tile", title: tool.path },
      el("span", { className: tool.found ? "dot yes" : "dot" }, tool.found ? "✓" : "✗"), el("b", { dir: "ltr" }, tool.name),
      tool.can_open ? el("button", { onclick: () => api("open_tool", tool.name) }, t("start")) : el("span"))))]));
}

function wirePages() {
  $("compare").addEventListener("click", compareRuns);
  $("projects").addEventListener("change", async () => {
    const project = state.settings.projects.find((p) => p.name === $("projects").value);
    if (!project || !mayReplace()) return;
    [$("project-name").value, $("program").value, $("scenarios").value] = [project.name, project.program, project.scenarios];
    await loadText();
  });
  $("project-save").addEventListener("click", async () => {
    state.settings.projects = await api("save_project", $("project-name").value, $("program").value, $("scenarios").value);
    fillProjects();
    $("projects").value = $("project-name").value.trim();
  });
  $("project-delete").addEventListener("click", async () => {
    if (!$("projects").value || !window.confirm(t("confirm_project"))) return;
    state.settings.projects = await api("delete_project", $("projects").value);
    fillProjects();
  });
}
