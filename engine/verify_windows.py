"""Verify a clean-room installation including an exported Windows game."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
os.chdir(root)
binary = root / "VeyraEngine.exe"
assert binary.is_file() and os.name == "nt"
assert not shutil.which("godot"), "Run this test on a clean Windows runner"
(root / "_sc_").touch()
templates = root / "editor_data/export_templates/4.8.stable"
templates.mkdir(parents=True, exist_ok=True)
for name in ["windows_release_x86_64.exe", "windows_debug_x86_64.exe",
             "windows_release_x86_64_console.exe", "windows_debug_x86_64_console.exe",
             "android_release.apk", "android_debug.apk"]:
    shutil.copyfile(root / "templates" / name, templates / name)


def check(label, args, expected, exe=binary):
    log = root / f"{label}.log"
    log.unlink(missing_ok=True)
    result = subprocess.run([exe, "--headless", "--log-file", str(log), *args], timeout=210)
    text = log.read_text(encoding="utf-8", errors="replace")
    print(text[-3000:], flush=True)
    assert result.returncode == 0 and all(word in text for word in expected), label
    assert "SCRIPT ERROR" not in text and "SHADER ERROR" not in text, label


project = ["--path", str(root / "runtime")]
check("import", project + ["--editor", "--import"], ["Veyra Engine"])
check("native", project + ["--script", str(root / "engine/check.gd")], ["VEYRA API PASS"])
check("route", project + ["--fixed-fps", "60", "--script", str(root / "playtest.gd")],
      ["PASS collected four gems", "VEYRA TONEMAP 5"])
subprocess.run([sys.executable, "test.py"], check=True, timeout=300)
game = root / "build/AmberCoast.exe"
game.parent.mkdir(exist_ok=True)
check("export", project + ["--export-release", "Windows", str(game)], ["Veyra Engine"])
check("packaged", ["--fixed-fps", "60", "--", "--test"],
      ["VEYRA PASS spawn floor, gems=4", "VEYRA TONEMAP 5"], game)
print("Veyra Windows editor, MCP, project and export PASS")
