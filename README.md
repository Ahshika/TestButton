# TestButton

**Point it at a program, write what should happen, press Test.** TestButton looks at the program, picks the free testing tools that fit it, runs them on a copy, and writes one report you can read.

![Results of a run](screenshots/results.png)

## Download

[**TestButton 2.2.0 for Windows**](https://github.com/Ahshika/TestButton/releases/tag/v2.2.0) (13 MB). The notes there say what is new and what has not been tried yet.

## What it does

- **One window for many kinds of program:** console programs, Windows programs with a window, websites, APIs, Android apps, source-code projects, hardware description code and boards.
- **Scenarios in plain words, Arabic or English.** No test code to write.
- **Automatic checks** next to your scenarios: code quality, known vulnerabilities, exposed secrets, bad input, load, accessibility and more, depending on the program.
- **Works on a copy.** After the run it compares the original files and tells you if anything changed.
- **Attack and load tests run against this computer only** and are refused for any other address.
- **An honest report.** A check that could not run is shown as *Not tested*, never as passed.
- **History:** compare two runs, run only the failed tests again, export a PDF.
- **Arabic and English, light and dark.**
- **A Windows setup** that shows everything it installs. Choose whole groups or single tools; they come from their official sites and are connected by themselves.
- **Add your own tester:** choose a testing program you downloaded, and it runs in every test and is in the report.

## A scenario

```text
scenario: add two numbers
type: 5
type: +
type: 3
expect: Result: 8
exit code: 0
faster than: 5
```

The same file works in Arabic:

```text
سيناريو: جمع رقمين
اكتب: 5
اكتب: +
اكتب: 3
متوقع: Result: 8
```

The calculator in [`example/`](example) has a mistake on purpose: dividing by zero crashes it. The red result in the picture above is TestButton catching it.

## Screenshots

| New test | Tools and simulators |
|---|---|
| ![New test](screenshots/new-test.png) | ![Tools and simulators](screenshots/tools.png) |

![The Arabic window](screenshots/arabic.png)

## Built with

Python 3.13, HTML, CSS and JavaScript in the Windows WebView2 through pywebview, PyInstaller and Inno Setup.

It drives tools made by others, among them Playwright, k6, Semgrep, Gitleaks, Trivy, OWASP ZAP, pytest, Maestro, FlaUI, QEMU and Renode. Each keeps its own licence.

## What is in this repository

This is a showcase. It holds the interface and the general parts of the code:

| Path | What it is |
|---|---|
| `app/ui/` | The window: page, styles, texts in both languages |
| `app/scenarios.py` | Reads the scenario file and explains mistakes by line number |
| `app/report.py` | Writes the report as one HTML page with no scripts |
| `app/target.py` | Works out what the user chose: file, folder, program or address |
| `app/library.py` | Settings, saved projects, history and PDF export |
| `app/i18n.py`, `app/places.py`, `app/window.py`, `app/main.py` | Languages, folders, the window, the start |
| `example/` | A small program and sample scenario files |

The test engine's code is not published, so **the code here does not run on its own**. To use the program, download the setup.

## Status

Version 2.2.0, for Windows. Its own test suite finished with 455 passed, 0 failed and 1 skipped on Windows 11.

Known limits:

- Installing the tools from the internet was tried with 9 of the 58 tools. The others have not been tried from their real sites.
- The setup has not been tried on a clean computer.
- Tests run on a copy, but this is not a sandbox. Do not test a program you do not trust, and add only testers you trust.

## Rights

Copyright © 2026 Ahmed Hassan. All rights reserved. The code is here to be read; no licence is given to copy, change or redistribute it. The setup is free to download and use, under the terms on its release page.
