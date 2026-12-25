"""Where this program keeps what it writes: in the project folder, or in the user's own data when installed."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from tools import HOME

INSTALLED = hasattr(sys, "_MEIPASS")
DATA = Path(os.environ["LOCALAPPDATA"], "TestButton") if INSTALLED else HOME
REPORTS = DATA / "reports"
SETTINGS_FILE = DATA / "settings.json"
