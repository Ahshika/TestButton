"""Reads the user's scenario file: plain lines of `word: value`, in Arabic or English."""
from __future__ import annotations

import codecs
import re
from dataclasses import dataclass, field
from pathlib import Path

from i18n import L, say, tr

# Each word the user may write, and the one name the program uses for it.
WORDS = {
    "scenario": ["سيناريو", "scenario"], "category": ["نوع", "category"],
    "run": ["تشغيل", "run"], "arguments": ["اضافات", "arguments"],
    "server": ["سيرفر", "server"], "url": ["رابط", "url"], "users": ["مستخدمين", "users"],
    "timeout": ["مهله", "timeout"], "data": ["بيانات", "data"], "board": ["لوحه", "board"],
    "faster": ["اسرع من", "faster than"],
    "type": ["اكتب", "type"], "click": ["اضغط", "click"], "open": ["افتح", "open"], "wait": ["انتظر", "wait"],
    "request": ["طلب", "request"], "header": ["هيدر", "header"], "body": ["جسم", "body"],
    "expect": ["متوقع", "expect"], "forbid": ["ممنوع", "forbid"],
    "exit": ["كود الخروج", "exit code"], "status": ["الحاله", "status"], "flow": ["فلو", "flow"],
}
KNOWN = {word: name for name, words in WORDS.items() for word in words}
SETTINGS = {"run", "server", "url", "users", "timeout", "data", "board"}
TEST_DATA = {"تجريبيه", "تجريبي", "test"}
NUMBERS = {"users", "timeout", "faster", "wait", "exit", "status"}
NORMAL, INVALID, EDGE = L("عادي", "Normal"), L("إدخال غلط", "Invalid input"), L("حدود", "Edge case")
FAILURE, SECURITY, PERFORMANCE = L("عطل", "Failure"), L("أمان", "Security"), L("أداء", "Performance")
CATEGORIES = {"عادي": NORMAL, "normal": NORMAL, "غلط": INVALID, "invalid": INVALID, "حدود": EDGE, "edge": EDGE,
              "عطل": FAILURE, "failure": FAILURE, "امان": SECURITY, "security": SECURITY,
              "اداء": PERFORMANCE, "performance": PERFORMANCE}
CHECKS = {"expect", "forbid", "exit", "status", "faster"}
SAME_LETTERS = str.maketrans("أإآةى", "اااهي", "ًٌٍَُِّْـ")
REPEAT = re.compile(r"\{(.+?)\*(\d+)\}")
MAX_REPEATED = 5_000_000
MAX_FILE_BYTES = 5_000_000


@dataclass
class Scenario:
    """One test the user described: its steps in order, and the lines it came from."""

    name: str
    line: int
    category: str = NORMAL
    steps: list[tuple[str, str]] = field(default_factory=list)

    def values(self, *names: str) -> list[str]:
        return [value for name, value in self.steps if name in names]

    def number(self, name: str, default: float) -> float:
        found = self.values(name)
        return float(found[-1]) if found else default

    @property
    def kind(self) -> str:
        """How to run it, decided by the words it uses."""
        used = {name for name, _ in self.steps}
        for word, kind in (("flow", "mobile"), ("request", "api"), ("open", "web"), ("click", "window")):
            if word in used:
                return kind
        return "console"

    @property
    def has_check(self) -> bool:
        return any(name in CHECKS for name, _ in self.steps)


@dataclass
class Plan:
    """Everything in the file: general settings, scenarios, and mistakes with their line numbers."""

    settings: dict[str, str] = field(default_factory=dict)
    scenarios: list[Scenario] = field(default_factory=list)
    mistakes: list[str] = field(default_factory=list)
    folder: Path = Path()


def simple(text: str) -> str:
    """One spelling for words people write in several ways: أداء/اداء, مهلة/مهله, extra spaces, capitals."""
    return " ".join(text.translate(SAME_LETTERS).lower().split())


def read(path: Path) -> Plan:
    """Read a scenario file. Mistakes are collected, not raised, so the user sees all of them at once."""
    plan = Plan(folder=path.resolve().parent)
    if path.stat().st_size > MAX_FILE_BYTES:
        plan.mistakes.append(tr("ملف السيناريوهات أكبر من 5 ميجا.", "The scenario file is bigger than 5 MB."))
        return plan
    for number, line in enumerate(read_text(path).splitlines(), 1):
        if line.strip() and not line.lstrip().startswith("#"):
            add_line(plan, number, line)
    plan.mistakes += [tr(f"سطر {s.line}: سيناريو «{s.name}» مفيهوش خطوات.", f"Line {s.line}: scenario '{s.name}' "
        f"has no steps.") for s in plan.scenarios if not s.steps]
    if not plan.scenarios and not plan.mistakes:
        plan.mistakes.append(tr("الملف مفيهوش ولا سيناريو. كل سيناريو بيبدأ بسطر: سيناريو: اسمه", "The file has no "
            "scenario. Each one starts with a line: scenario: its name"))
    return plan


def read_text(path: Path) -> str:
    """Notepad can save as UTF-8, UTF-16, or the old Arabic code page; accept all three."""
    data = path.read_bytes()
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1256", errors="replace")


def add_line(plan: Plan, number: int, line: str) -> None:
    """Put one line in the right place, or record what is wrong with it."""
    word, colon, value = line.partition(":")
    name = KNOWN.get(simple(word))
    value = value.strip()
    problem = mistake_in(name, value, bool(colon), bool(plan.scenarios))
    if problem:
        plan.mistakes.append(tr(f"سطر {number}: {problem} «{line.strip()[:60]}»", f"Line {number}: {say(problem)} "
            f"'{line.strip()[:60]}'"))
    elif name == "scenario":
        plan.scenarios.append(Scenario(value, number))
    elif name == "category":
        plan.scenarios[-1].category = CATEGORIES[simple(value)]
    elif plan.scenarios:
        plan.scenarios[-1].steps.append((name, value))
    else:
        plan.settings[name] = value


def mistake_in(name: str | None, value: str, has_colon: bool, inside: bool) -> str:
    """Why this line cannot be used; empty when it is fine."""
    if not has_colon or name is None:
        return tr("كلمة مش معروفة. شوف الكلمات المسموحة في ملف المثال.", "Unknown word. See the allowed words in "
            "the example file.")
    if not inside and name != "scenario" and name not in SETTINGS:
        return tr("السطر ده لازم ييجي بعد سطر «سيناريو:».", "This line must come after a 'scenario:' line.")
    if not value and name != "type":
        return tr("القيمة ناقصة بعد النقطتين.", "The value after the colon is missing.")
    if name in NUMBERS and not re.fullmatch(r"-?\d+(\.\d+)?", value):
        return tr("لازم رقم.", "A number is needed.")
    if any(int(count) == 0 for _, count in REPEAT.findall(value)):
        return tr("التكرار لازم يكون مرة واحدة على الأقل.", "The repeat count must be at least one.")
    if name == "data" and simple(value) not in TEST_DATA:
        return tr("البيانات لازم تكون: تجريبية.", "The data line must be: data: test.")
    if name == "category" and simple(value) not in CATEGORIES:
        return tr("النوع لازم يكون: عادي، غلط، حدود، عطل، أمان، أداء.", "The type must be: normal, invalid, edge, "
            "failure, security, performance.")
    return too_much(value)


def too_much(value: str) -> str:
    total = sum(len(text) * int(count) for text, count in REPEAT.findall(value))
    return tr("التكرار أكبر من 5 مليون حرف.", "The repeat is more than 5 million "
        "characters.") if total > MAX_REPEATED else ""


def expand(value: str) -> str:
    """{A*1000} becomes a thousand A letters, for testing very long input."""
    return REPEAT.sub(lambda m: m[1] * int(m[2]), value)
