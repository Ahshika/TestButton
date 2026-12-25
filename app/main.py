"""Start here. No arguments opens the window; a program and a scenario file run without one."""
from __future__ import annotations

import ctypes
import sys

import delivery
import kit
import library
import places
import report
import runner
import window
from core import Result, Status
from i18n import LANGUAGES, say, use
from target import BadTarget

ALL_GOOD, SOMETHING_FAILED, NOT_TESTED = 0, 1, 2
ONLY_SCENARIOS = "--scenarios-only"
LANGUAGE = "--lang="
GET_TOOLS = "--get-tools"
HELP = """Usage: TestButton [--scenarios-only] [--lang=ar|en] [PROGRAM SCENARIO_FILE]
PROGRAM is a file, a folder or a web address. With no arguments the window opens.
--scenarios-only  play the written scenarios and skip the automatic checks
--get-tools       bring the tools chosen in the setup that are not here yet, and wait until they are
--lang=en         messages and the report in English (the default is Arabic)
Exit code: 0 all passed, 1 something failed, 2 something was not tested or the input was bad."""


def main(arguments: list[str]) -> int:
    if places.INSTALLED:
        # Programs started from here must load their own libraries, not the ones packed with this program.
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    # TestButton.exe has no console, so it always opens the window; TestButton-cli.exe is the one with text.
    if not arguments or sys.stdout is None:
        window.show()
        return ALL_GOOD
    sys.stdout.reconfigure(encoding="utf-8")
    options = [one for one in arguments if one == ONLY_SCENARIOS or one.startswith(LANGUAGE)]
    paths = [one for one in arguments if one not in options]
    language = next((one.removeprefix(LANGUAGE) for one in options if one.startswith(LANGUAGE)), LANGUAGES[0])
    if paths == [GET_TOOLS]:
        use(language)
        return get_tools()
    if len(paths) != 2 or language not in LANGUAGES:
        print(HELP)
        return ALL_GOOD if arguments in (["-h"], ["--help"]) else NOT_TESTED
    use(language)
    request = runner.Request(*paths, only_scenarios=ONLY_SCENARIOS in options, language=language,
                             theme=library.settings()["theme"])
    try:
        run = runner.press(request, show_line)
    except (BadTarget, runner.BadPlan) as problem:
        print(problem)
        return NOT_TESTED
    print(run.page)
    if run.count(Status.FAIL):
        return SOMETHING_FAILED
    return NOT_TESTED if run.count(Status.BLOCKED) else ALL_GOOD


def get_tools() -> int:
    """For a setup without questions: the same work as the window does, with one line for every part."""
    wanted, shown = delivery.read_wanted(), set()

    def tell(name: str, number: int, total: int, _text: str) -> None:
        if name not in shown:
            shown.add(name)
            print(f"[{number}/{total}] {name}", flush=True)

    try:
        failed = kit.bring(delivery.order_of(wanted), tell)
    except kit.Failed as problem:
        print(problem)
        return NOT_TESTED
    for name, reason in failed.items():
        print(f"FAIL {name}: {reason}")
    return SOMETHING_FAILED if failed else ALL_GOOD


def show_line(_done: int, _total: int, _title: str, result: Result | None) -> None:
    """Scenarios are numbered; automatic checks say so, and those the program does not need are left to the report."""
    if result is None or result.status == Status.SKIP:
        return
    kind = f"[{result.place}]" if result.place else "[check]"
    label = say(report.LABELS[result.status])
    print(f"{kind} {result.status} ({label}) {result.title}: {indented(result.summary)}", flush=True)
    for detail in result.details:
        print(f"    {indented(detail)}")


def indented(text: str) -> str:
    """Every further line starts inside, so a tool's output cannot look like a result line."""
    return "\n    ".join(text.splitlines())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
