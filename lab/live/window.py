"""Open a generated HTML page in its own app-style Microsoft Edge window (no address bar or tabs)."""
import os
import subprocess
from pathlib import Path

EDGE = [Path(os.environ.get(v, "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        for v in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData")]


def open_page(path, edges=EDGE, popen=subprocess.Popen, startfile=getattr(os, "startfile", None)):
    """Edge --app window when Edge is installed, else the default browser. Returns how the page was opened."""
    url = Path(path).resolve().as_uri()
    edge = next((e for e in edges if e.is_file()), None)
    if edge:
        popen([str(edge), f"--app={url}", "--window-size=1400,900"])
        return "edge-app"
    if startfile:
        startfile(path)
        return "default"
    return "not opened"
