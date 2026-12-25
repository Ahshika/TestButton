"""What is kept between runs: settings, saved projects, the history of runs, and PDF copies of reports."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any

import tools
from core import Status
from i18n import LANGUAGES, tr
from places import REPORTS, SETTINGS_FILE

if TYPE_CHECKING:
    from runner import Run

DEFAULTS = {"language": "ar", "theme": "system", "only_scenarios": False, "skip": [], "projects": []}
FOLDER_NAME = re.compile(r"[^\\/:]+")
HISTORY_SHOWN = 200
PDF_SECONDS = 90


def read(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write(path: Path, data: Any) -> None:
    """Whole file or nothing: a crash in the middle leaves the old one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    half = path.with_suffix(".tmp")
    half.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    half.replace(path)


def settings() -> dict[str, Any]:
    saved = read(SETTINGS_FILE, {})
    saved = saved if isinstance(saved, dict) else {}
    found = {key: saved.get(key, value) for key, value in DEFAULTS.items()}
    if found["language"] not in LANGUAGES:
        found["language"] = DEFAULTS["language"]
    return found


def change(**values: Any) -> dict[str, Any]:
    new = settings() | {key: value for key, value in values.items() if key in DEFAULTS}
    write(SETTINGS_FILE, new)
    return new


def save_project(name: str, program: str, scenarios: str) -> list[dict[str, str]]:
    name = name.strip()
    others = [one for one in settings()["projects"] if one["name"] != name]
    if name:
        others.append({"name": name, "program": program, "scenarios": scenarios})
    return change(projects=sorted(others, key=lambda one: one["name"].lower()))["projects"]


def delete_project(name: str) -> list[dict[str, str]]:
    return change(projects=[one for one in settings()["projects"] if one["name"] != name])["projects"]


def save_run(run: Run) -> None:
    write(run.folder / "run.json", {
        "name": run.target.name, "program": str(run.target.path or run.target.url),
        "scenarios": str(run.scenario_file), "started": run.started.isoformat(timespec="seconds"),
        "seconds": round(run.seconds, 1), "only_scenarios": run.only_scenarios,
        "counts": {status.name: run.count(status) for status in Status},
        "results": [{"key": r.key, "title": r.title, "group": r.group, "status": r.status.name,
                     "summary": r.summary, "details": r.details, "seconds": r.seconds} for r in run.results]})


def folder_of(run_id: str) -> Path:
    """A run is named by its folder; a name that could point elsewhere is refused."""
    if not FOLDER_NAME.fullmatch(run_id) or run_id in (".", "..") or not (REPORTS / run_id).is_dir():
        raise ValueError(tr("التشغيل ده مش موجود.", "That run does not exist."))
    return REPORTS / run_id


def history() -> list[dict[str, Any]]:
    """Past runs, newest first, without their full results."""
    found = []
    for folder in REPORTS.glob("*"):
        data = read(folder / "run.json", None)
        if isinstance(data, dict):
            found.append({key: value for key, value in data.items() if key != "results"} | {"id": folder.name})
    return sorted(found, key=lambda one: one.get("started", ""), reverse=True)[:HISTORY_SHOWN]


def one_run(run_id: str) -> dict[str, Any]:
    return read(folder_of(run_id) / "run.json", {}) | {"id": run_id}


def compare(older: str, newer: str) -> list[dict[str, str]]:
    """Every test whose result differs between two runs, or that only one of them has."""
    before, after = ({r["title"]: r["status"] for r in one_run(i).get("results", [])} for i in (older, newer))
    return [{"title": title, "before": before.get(title, ""), "after": after.get(title, "")}
            for title in dict.fromkeys([*before, *after]) if before.get(title) != after.get(title)]


def failed_keys(run_id: str) -> list[str]:
    return [r["key"] for r in one_run(run_id).get("results", []) if r["status"] in ("FAIL", "BLOCKED") and r["key"]]


def export_pdf(run_id: str, target: Path) -> None:
    """Edge prints the finished report to a PDF; the page itself has no scripts."""
    page = folder_of(run_id) / "report.html"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        made = Path(folder, "report.pdf")
        subprocess.run(tools.command("browser", "--headless", "--disable-gpu", f"--user-data-dir={folder}/profile",
                                     "--no-pdf-header-footer", f"--print-to-pdf={made}", page.as_uri()),
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=PDF_SECONDS, check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        shutil.copy(made, target)
