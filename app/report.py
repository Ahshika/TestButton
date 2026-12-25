"""Writes the result of one run as a single HTML page that works without the internet."""
from __future__ import annotations

import base64
from html import escape
from typing import TYPE_CHECKING
from urllib.parse import quote

import play
from core import Result, Status
from i18n import L, language, say, tr

if TYPE_CHECKING:
    from runner import Run

LABELS = {Status.PASS: L("نجح", "Passed"), Status.WARN: L("محتاج نظرة", "Needs a look"),
          Status.FAIL: L("فشل", "Failed"), Status.BLOCKED: L("ماتختبرش", "Not tested"),
          Status.SKIP: L("مش مطلوب", "Not needed")}
THEMES = ("system", "light", "dark")
LIGHT = "--bg:#f5f6f8;--card:#fff;--line:#d9dde4;--text:#1c2330;--soft:#56607a;--code:#f0f2f5;--link:#1f5fbf"
DARK = "--bg:#0f131a;--card:#171d27;--line:#2b3445;--text:#e6e9ef;--soft:#9aa4b8;--code:#10151d;--link:#7fb0ff"

# The page shows text written by the tested program, so scripts and outside content are switched off.
PAGE = """<!doctype html>
<html lang="{lang}" dir="{direction}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title><style>
{colours}
body {{ font: 16px/1.6 "Segoe UI", Tahoma, sans-serif; margin: 0 auto; max-width: 1000px; padding: 24px;
  background: var(--bg); color: var(--text); }}
a {{ color: var(--link); }}
h1 {{ margin: 0; }} h2 {{ font-size: 1.1rem; margin: 0; }} h3 {{ font-size: .9rem; margin: 12px 0 4px; }}
section {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px; margin: 16px 0;
  border-inline-start: 6px solid var(--tone); }}
pre {{ background: var(--code); padding: 10px; margin: 0; border-radius: 6px; white-space: pre-wrap;
  overflow-wrap: anywhere; unicode-bidi: plaintext; font: 14px/1.5 Consolas, monospace; }}
.tag {{ background: var(--tone); color: #fff; border-radius: 4px; padding: 2px 10px; font-size: .85rem; }}
img {{ max-width: 100%; max-height: 420px; border: 1px solid var(--line); border-radius: 6px; margin-top: 12px; }}
.attention {{ list-style: none; padding: 0; }} .attention li {{ margin: 8px 0; }}
.group {{ font-size: 1.3rem; margin-top: 32px; }}
.head {{ display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }} .muted {{ color: var(--soft); }}
.PASS {{ --tone: #1b7a3d; }} .FAIL {{ --tone: #b3261e; }} .WARN {{ --tone: #8a5a00; }}
.BLOCKED, .NOT {{ --tone: #56607a; }}
</style></head><body><main>{body}</main></body></html>
"""


def colours(theme: str) -> str:
    """'system' follows Windows; the other two stay as chosen."""
    if theme == "system":
        return f":root {{ {LIGHT} }} @media (prefers-color-scheme: dark) {{ :root {{ {DARK} }} }}"
    return f":root {{ {DARK if theme == 'dark' else LIGHT} }}"


def write(run: Run) -> None:
    run.folder.mkdir(parents=True, exist_ok=True)
    shown = [result for result in run.results if result.status != Status.SKIP]
    # The user's own scenarios come first, whatever the order they ran in.
    groups = sorted(dict.fromkeys(result.group for result in shown), key=lambda group: group != say(play.GROUP))
    cards = [card(run, result, place) for place, result in enumerate(shown)]
    body = heading(run) + warnings(run) + attention(shown) + "".join(
        f'<h2 class="group">{escape(group)}</h2>' + "".join(cards[n] for n, r in enumerate(shown) if r.group == group)
        for group in groups) + left_out(run)
    arabic = language() == "ar"
    title = escape(tr("تقرير", "Report") + f" {run.target.name}")
    page = PAGE.format(lang=language(), direction="rtl" if arabic else "ltr", title=title,
                       colours=colours(run.theme), body=body)
    run.page.write_text(page, encoding="utf-8")


def tag(status: Status, text: str) -> str:
    return f'<span class="tag {status}">{escape(text)}</span>'


def heading(run: Run) -> str:
    counts = " ".join(tag(s, f"{say(label)}: {run.count(s)}") for s, label in LABELS.items()
                      if run.count(s) and s != Status.SKIP)
    done = len(run.results) - run.count(Status.SKIP)
    tests, seconds = tr("اختبار", "tests"), tr("ثانية", "seconds")
    order = tr("السيناريوهات اشتغلت بترتيب الملف على نسخة مؤقتة واحدة، فاللي سيناريو بيحفظه بيشوفه اللي بعده.",
               "Scenarios ran in file order on one temporary copy, so what one saves the next one sees.")
    return (f"<h1>{escape(tr('تقرير', 'Report'))} {escape(run.target.name)}</h1>"
            f'<p class="muted">{run.started:%Y-%m-%d %H:%M} · {done} {tests} · {run.seconds:.1f} {seconds}</p>'
            f"<p>{counts}</p>{block(tr('البرنامج', 'Program'), str(run.target.path or run.target.url))}"
            f"{block(tr('ملف السيناريوهات', 'Scenario file'), str(run.scenario_file))}"
            f'<p class="muted">{order}</p>')


def warnings(run: Run) -> str:
    """Whether the user's own files stayed as they were, and which files the copy is missing."""
    text = ""
    if run.changed:
        text += alert(tr("ملفات أصلية اتغيرت وقت الاختبار (من البرنامج أو من حد شغال عليها)",
                         "Original files changed during the test (by the program or by someone working on them)"),
                      run.changed)
    else:
        same = tr(f"الملفات الأصلية زي ما هي: اتقارن حجم ووقت {run.originals} ملف.",
                  f"Original files unchanged: compared the size and time of {run.originals} files.")
        text += f'<p class="muted">{same}</p>'
    if run.live:
        text += alert(tr("الاختبار راح على برنامج شغال فعلًا، مش على نسخة",
                         "The test went to a program that is really running, not to a copy"), [run.live])
    if run.unread:
        text += alert(tr("ملفات ماتنسختش", "Files that could not be copied"), run.unread)
    if run.left_behind:
        text += alert(tr("النسخة المؤقتة ماتمسحتش، وتقدر تمسحها بإيدك",
                         "The temporary copy was not deleted; you can delete it yourself"), [run.left_behind])
    if run.target.cut:
        text += alert(tr("الفولدر كبير جدًا", "The folder is very big"), [tr(
            "اتنسخ أول 20000 ملف بس، فممكن سيناريو يفشل بسبب ملف ناقص.",
            "Only the first 20000 files were copied, so a scenario may fail because a file is missing.")])
    return text


def alert(title: str, lines: list[str]) -> str:
    return f'<section class="WARN"><h2>{escape(title)}</h2><pre>{escape(chr(10).join(lines))}</pre></section>'


def block(title: str, text: str) -> str:
    return (f"<h3>{title}</h3>" if title else "") + f"<pre>{escape(text)}</pre>" if text else ""


def attention(shown: list[Result]) -> str:
    """Everything that did not simply pass, first thing on the page, each leading to its details."""
    lines = "".join(
        f'<li>{tag(r.status, say(LABELS[r.status]))} <a href="#r{n}">{escape(r.title)}</a>: '
        f"{escape(r.details[0] if r.details else r.summary)}</li>"
        for status in (Status.FAIL, Status.BLOCKED, Status.WARN) for n, r in enumerate(shown) if r.status == status)
    title = tr("محتاج انتباهك", "Needs your attention")
    return f'<h2 class="group">{title}</h2><ul class="attention">{lines}</ul>' if lines else ""


def left_out(run: Run) -> str:
    """The checks this program did not need, so nothing looks forgotten."""
    note = ""
    if run.only_scenarios:
        note = tr("إنت اخترت السيناريوهات بس، فالفحوصات التلقائية ماشتغلتش.",
                  "You chose scenarios only, so the automatic checks did not run.")
    elif run.partial:
        note = tr("اتشغّل جزء بس من الاختبارات، حسب اختيارك.", "Only part of the tests ran, as you chose.")
    note = f'<p class="muted">{note}</p>' if note else ""
    lines = [f"{result.title}: {result.summary}" for result in run.results if result.status == Status.SKIP]
    title = tr("فحوصات مش مطلوبة للبرنامج ده", "Checks this program does not need")
    return note + (f'<h2 class="group">{title}</h2>{block("", chr(10).join(lines))}' if lines else "")


def picture(run: Run, result: Result) -> str:
    """Kept inside the page, so the report can be moved or sent as one file."""
    if not result.picture:
        return ""
    data = base64.b64encode((run.folder / result.picture).read_bytes()).decode()
    return f'<img alt="{tr("آخر شكل للشاشة", "Last look of the screen")}" src="data:image/png;base64,{data}">'


def card(run: Run, result: Result, place: int) -> str:
    """One result: what was given, what was expected, what happened."""
    number = f"{result.place.partition('/')[0]}. " if result.place else ""
    ended = "" if result.code is None else f" · {tr('كود الخروج', 'exit code')} {result.code}"
    ran = (f"{result.seconds} {tr('ثانية', 's')} · {result.memory_mb:g} {tr('ميجا', 'MB')}{ended}" if result.command
           else tr("من غير برنامج خارجي", "no outside program"))
    raw = (f' · <a href="{quote(result.raw)}">{tr("المخرجات الأصلية", "original output")}</a>' if result.raw else "")
    actual = (result.actual or tr("(ماكتبش حاجة)", "(wrote nothing)")) if result.command else ""
    return (f'<section id="r{place}" class="{result.status}">'
            f'<div class="head">{tag(result.status, say(LABELS[result.status]))}'
            f"<h2>{number}{escape(result.title)}</h2>"
            f'<span class="muted">{escape(result.category or result.tool)}</span></div>'
            f"<p>{escape(result.summary)}</p>{block(tr('ليه الفحص ده', 'Why this check'), result.why)}"
            f"{block(tr('التفاصيل', 'Details'), chr(10).join(result.details))}"
            f"{block(tr('الإدخال', 'Input'), result.given)}{block(tr('المتوقع', 'Expected'), result.expected)}"
            f"{block(tr('اللي حصل (آخر سطور)', 'What happened (last lines)'), actual)}"
            f"{block(tr('الأمر', 'Command'), result.command)}"
            f'<p class="muted">{ran}{raw}</p>{picture(run, result)}</section>')
