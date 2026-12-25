"""The window: the page in app/ui shown by the Windows web view, talking to webapi.Api."""
from __future__ import annotations

import webview

import library
from i18n import use
from tools import HOME
from webapi import Api

PAGE = HOME / "app" / "ui" / "index.html"


def show() -> None:
    api = Api()
    window = webview.create_window("TestButton", str(PAGE), js_api=api, width=1200, height=820, min_size=(940, 640))
    api._window = window
    window.events.closing += api._finish
    use(library.settings()["language"])
    api._delivery.go_on()
    webview.start(gui="edgechromium")
