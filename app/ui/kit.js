"use strict";
// The part of the tools page that brings more tools.
const chosenKit = new Set();
let kitGroups = [];
let kitTimer = 0;

const gigabytes = (megabytes) => (megabytes < 1000 ? `${megabytes} MB` : `${(megabytes / 1024).toFixed(1)} GB`);

function kitTile(group) {
  const box = el("input", { type: "checkbox", checked: group.ready || chosenKit.has(group.id), disabled: group.ready });
  box.addEventListener("change", () => {
    if (box.checked) chosenKit.add(group.id); else chosenKit.delete(group.id);
    showKitSum();
  });
  const size = group.ready ? t("kit_ready") : `${t("kit_download")} ${gigabytes(group.download)} · ${t("kit_disk")} ${gigabytes(group.disk)}`;
  return el("label", { className: "tile kit", title: group.licences.join("\n") }, box,
    el("div", { className: "grow" }, el("b", {}, group.title), el("div", { className: "muted" }, size)));
}

function showKitSum() {
  const chosen = kitGroups.filter((group) => chosenKit.has(group.id));
  const android = chosen.some((group) => group.android);
  $("android-ask").hidden = !android;
  $("kit-sum").textContent = chosen.length ? `${t("kit_at_most")} ${gigabytes(chosen.reduce((sum, g) => sum + g.download, 0))}` : "";
  $("kit-get").disabled = !chosen.length || (android && !$("android-ok").checked);
}

async function loadKit() {
  kitGroups = await api("kit_groups");
  for (const group of kitGroups) if (group.ready) chosenKit.delete(group.id);
  $("kit").replaceChildren(...kitGroups.map(kitTile));
  showKitSum();
  await watchKit();
}

async function watchKit() {
  clearTimeout(kitTimer);
  const now = await api("kit_state");
  $("kit-stop").hidden = !now.running;
  $("kit-get").hidden = $("kit-all").hidden = now.running;
  $("kit-text").textContent = now.running ? `${now.done}/${now.total} · ${now.text}` : "";
  $("kit-failed").replaceChildren(...now.failed.map((text) => el("li", {}, text)));
  if (now.running) kitTimer = setTimeout(async () => {
    await watchKit();
    if (!(await api("kit_state")).running) { await loadKit(); await loadTools(); }
  }, 1000);
}

$("android-ok").addEventListener("change", showKitSum);
$("kit-all").addEventListener("click", () => {
  for (const group of kitGroups) if (!group.ready) chosenKit.add(group.id);
  $("kit").replaceChildren(...kitGroups.map(kitTile));
  showKitSum();
});
$("kit-get").addEventListener("click", async () => {
  await api("kit_start", [...chosenKit], $("android-ok").checked);
  await watchKit();
});
$("kit-stop").addEventListener("click", () => api("kit_stop"));
