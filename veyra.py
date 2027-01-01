"""Veyra 0.2 • stdio only, project-local files. Python 3.10+."""

import shutil, base64, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GAME = ROOT / "runtime"
LEVEL = GAME / "level.json"
OUT = ROOT / "build"
VERSION = "0.2.0"
RIGA_VERSION = "1.2"
RIGA_FILE = f"Riga-Latest-{RIGA_VERSION}.exe"
RIGA_SHA256 = "65b92e73ccdcb2419e29eb88a990073163e7629055d222449a253dba191db187"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def number(n, a, b):
    return type(n) in (int, float) and a <= n <= b


def vector(v, lo=-100):
    return isinstance(v, list) and len(v) == 3 and all(number(x, lo, 100) for x in v)


def color(v):
    return isinstance(v, str) and re.fullmatch("[a-fA-F0-9]{6}", v)


def validate(s):
    require(
        isinstance(s, dict)
        and set(s) <= {"title", "seed", "sky", "water", "spawn", "objects", "light"},
        "unknown field",
    )
    require(isinstance(s["title"], str) and 0 < len(s["title"]) <= 36, "title")
    require(type(s["seed"]) is int and abs(s["seed"]) < 2**31, "seed")
    require(color(s["water"]) and color(s["sky"]), "hex RRGGBB")
    require(vector(s["spawn"]), "spawn")
    require(
        isinstance(s["objects"], list) and 1 <= len(s["objects"]) <= 1500,
        "object count",
    )
    light = s.get("light", {})
    require(
        isinstance(light, dict)
        and set(light) <= {"altitude", "azimuth", "fog", "tint", "energy"},
        "light keys",
    )
    for k, lo, hi in [
        ("fog", 0, 0.08),
        ("altitude", 3, 90),
        ("azimuth", -360, 360),
        ("energy", 0, 4),
    ]:
        if k in light:
            require(number(light[k], lo, hi), k)
    require(color(light.get("tint", "ffffff")), "tint")
    kinds = set()
    for i, o in enumerate(s["objects"]):
        k = o["kind"]
        require(
            k in ["block", "gem", "tree", "rock"] and vector(o["pos"]), f"object {i}"
        )
        keys = {"kind", "pos"} | {
            "block": {"size", "color", "shore"},
            "rock": {"size", "color"},
            "gem": {"color"},
            "tree": {"height"},
        }[k]
        require(
            set(o) <= keys and color(o.get("color", "ffffff")), f"keys or color {i}"
        )
        if "shore" in o:
            require(type(o["shore"]) is bool and "color" in o, "shore requires color")
        if k in ("block", "rock"):
            require(vector(o["size"], 0.05), f"size {i}")
        require(number(o.get("height", 3), 0.2, 20), f"height {i}")
        kinds.add(k)
    require({"block", "gem"} <= kinds, "include a solid block and a gem")


def rev(raw):
    return hashlib.sha256(raw).hexdigest()


def editor():
    explicit = os.environ.get("VEYRA_ENGINE")
    if explicit:
        path = Path(explicit).expanduser().resolve()
        require(path.is_file(), "Check VEYRA_ENGINE")
        return str(path)
    local = ROOT / ("VeyraEngine.exe" if os.name == "nt" else "VeyraEngine")
    if local.is_file():
        return str(local)
    found = shutil.which("VeyraEngine")
    require(found, "Place VeyraEngine.exe next to veyra.py or set VEYRA_ENGINE")
    return found


def create_project(name, dimension):
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}", name),
            "Use a short project name starting with A-Z, letters, digits, - and _ only")
    require(not re.fullmatch(r"(con|prn|aux|nul|com[0-9]|lpt[0-9])", name, re.I), "reserved name")
    require(dimension in ("2D", "3D"), "choose 2D or 3D")
    base = ROOT / "projects"
    base.mkdir(exist_ok=True)
    require(base.resolve().parent == ROOT and not base.is_symlink(), "invalid projects folder")
    dest = base / name
    dest.mkdir()
    project = dest / "project.godot"
    scene = '[gd_scene format=3]\n\n[node name="Main" type="Node' + dimension + '"]\n'
    if dimension == "3D":
        scene += """
[node name="Camera" type="Camera3D" parent="."]
position = Vector3(0, 1.5, 5)
rotation_degrees = Vector3(-16, 0, 0)
current = true

[node name="Sun" type="DirectionalLight3D" parent="."]
rotation_degrees = Vector3(-42, -30, 0)
shadow_enabled = true
"""
    (dest / "main.tscn").write_text(scene, encoding="utf-8")
    project.write_text(f"""config_version=5
[application]
config/name="{name}"
run/main_scene="res://main.tscn"
[rendering]
renderer/rendering_method="mobile"
textures/vram_compression/import_etc2_astc=true
""", encoding="utf-8")
    return {"project": str(project), "dimension": dimension}


def run(action):
    OUT.mkdir(exist_ok=True)
    png = OUT / "view.png"
    logfile = OUT / (action + ".log")
    logfile.unlink(missing_ok=True)
    args = [editor(), "--log-file", str(logfile), "--path", str(GAME), "--audio-driver", "Dummy"]
    if action == "preview":
        png.unlink(missing_ok=True)
        args += [
            "--disable-render-loop",
            "--resolution",
            "960x540",
            "--fixed-fps",
            "60",
            "--",
            "--photo",
        ]
    elif action == "test":
        args += ["--headless", "--fixed-fps", "60", "--", "--test"]
    else:
        target = {"windows": "Windows", "android": "Android"}[action]
        dest = OUT / ("Veyra-Coast.exe" if target == "Windows" else "unsigned.apk")
        args += ["--headless", "--export-release", target, str(dest)]
    proc = subprocess.run(
        args, capture_output=True, timeout=260, env=dict(os.environ, VEYRA_PNG=str(png))
    )
    log = (proc.stdout + proc.stderr).decode(errors="replace")
    if logfile.exists():
        file_log = logfile.read_text(encoding="utf-8", errors="replace")
        if file_log.strip() not in log:
            log = file_log + "\n" + log
    require(proc.returncode == 0 and "ERROR:" not in log, log[-2200:] or "Veyra failed")
    if action == "test":
        require("VEYRA PASS" in log, "invalid spawn")
    if action == "preview":
        return [
            dict(
                type="image",
                mimeType="image/png",
                data=base64.b64encode(png.read_bytes()).decode(),
            )
        ]
    if action != "test":
        require(dest.exists(), "No build output")
        return str(dest)
    return log.strip()


def test_riga():
    """Load only the known Windows release as a pack, with disposable save data."""
    source = Path(os.environ.get("VEYRA_RIGA", ROOT / RIGA_FILE)).expanduser()
    require(source.is_file(), f"Place {RIGA_FILE} next to veyra.py or set VEYRA_RIGA")
    data = (Path(os.environ["APPDATA"]) if os.name == "nt" else
            Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")))
    data.mkdir(parents=True, exist_ok=True)
    binary = str(Path(editor()).resolve())
    with tempfile.TemporaryDirectory(prefix="veyra-riga-") as work:
        folder = Path(work)
        pack = folder / "game.exe"
        digest = hashlib.sha256()
        with source.open("rb") as src, pack.open("xb") as dst:
            for block in iter(lambda: src.read(1024 * 1024), b""):
                digest.update(block)
                dst.write(block)
        require(digest.hexdigest() == RIGA_SHA256, f"Expected official Riga {RIGA_VERSION} Windows build")
        with tempfile.TemporaryDirectory(prefix="VeyraRigaCheck-", dir=data) as user:
            (folder / "override.cfg").write_text(
                '[application]\nconfig/use_custom_user_dir=true\n'
                f'config/custom_user_dir_name="{Path(user).name}"\n', encoding="utf-8"
            )
            log = folder / "check.log"
            cmd = [binary, "--headless", "--main-pack", str(pack),
                   "--fixed-fps", "60", "--log-file", str(log), "--", "--riga-check"]
            if os.name != "nt":
                cmd.append("--desktop-preview")
            result = subprocess.run(cmd, cwd=folder, capture_output=True, timeout=180)
            output = (result.stdout + result.stderr).decode(errors="replace")
            if log.is_file():
                output += log.read_text(encoding="utf-8", errors="replace")
            require(result.returncode == 0 and "ERROR:" not in output,
                    output[-1400:] or f"Riga exited with code {result.returncode}")
            marker = Path(user) / "riga-check.txt"
            require(marker.is_file() and marker.read_text().strip() == "PASS " + RIGA_VERSION,
                    "Riga did not confirm the expected version in the isolated profile")
            require("PASS packaged scene, desktop menu, keyboard, walking and flight" in output,
                    "Riga did not complete the control checks")
            return {"status": "PASS", "game": "Riga", "version": RIGA_VERSION,
                    "checks": ["city", "desktop_menu", "keyboard", "walk", "flight"],
                    "headless": True}


def call(name, args):
    if name == "test_riga":
        require(not args, "test_riga takes no arguments")
        return test_riga()
    if name == "create_project":
        return create_project(args["name_of_project"], args["dimension"])
    raw = LEVEL.read_bytes()
    s = json.loads(raw)
    if name == "read_scene":
        return {"revision": rev(raw), "scene": s}
    if name == "write_scene":
        require(args["revision"] == rev(raw), "scene changed, read again")
        s = args["scene"]
        validate(s)
        OUT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            path = Path(folder) / "new.json"
            path.write_text(
                json.dumps(s, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            require(LEVEL.read_bytes() == raw, "conflict")
            (OUT / (rev(raw) + ".json")).write_bytes(raw)
            os.replace(path, LEVEL)
        return {"revision": rev(LEVEL.read_bytes())}
    validate(s)
    if name == "export_game":
        return (
            run(args["target"])
            if args["target"] in ["windows", "android"]
            else require(False, "bad target")
        )
    require(name in ["preview", "test"], "unknown tool")
    return run(name)


def tool(name, description, **fields):
    return dict(
        name=name,
        description=description,
        inputSchema=dict(
            type="object",
            properties=fields,
            required=list(fields),
            additionalProperties=False,
        ),
    )


TOOLS = [
    tool(
        "create_project",
        "Create a separate native Veyra project under projects/. Does not replace the active Amber Coast sample. Edit the returned project directly using your workspace tools.",
        name_of_project={"type": "string", "pattern": "^[A-Za-z][A-Za-z0-9_-]{0,47}$"},
        dimension={"type": "string", "enum": ["2D", "3D"]},
    ),
    tool("read_scene", "Read the complete editable level and its revision."),
    tool(
        "write_scene",
        "Replace this level. Read first. XYZ in metres, Y up. block or decorative rock: pos,size,color; tree: pos,height; gem: pos,color. Six hex digits per color. light: altitude,azimuth,energy,tint,fog. Then run test.",
        revision={"type": "string"},
        scene={"type": "object"},
    ),
    tool("test", "Run headless spawn and physics validation for Amber Coast."),
    tool("test_riga", "Check the local Riga 1.2 Windows release with the editor. Tests city loading, menu, keyboard, walking and flight offline with disposable saves."),
    tool(
        "preview",
        "Render one game frame as PNG. Requires display and GPU or software renderer.",
    ),
    tool(
        "export_game",
        "Export game with installed Veyra templates. Android output requires signing.",
        target={"type": "string", "enum": ["windows", "android"]},
    ),
]


def reply(method, p):
    if method == "initialize":
        version = p.get("protocolVersion")
        return dict(
            protocolVersion=version
            if version in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
            else "2025-06-18",
            capabilities={"tools": {}},
            serverInfo={"name": "veyra", "version": VERSION},
        )
    if method == "ping":
        return {}
    if method == "tools/list":
        return dict(tools=TOOLS)
    if method == "tools/call":
        try:
            data = call(p["name"], p.get("arguments", {}))
            return dict(
                content=data
                if isinstance(data, list)
                else [dict(type="text", text=json.dumps(data, ensure_ascii=False))]
            )
        except Exception as e:
            return dict(isError=True, content=[dict(type="text", text=str(e))])
    raise LookupError


def serve():
    for line in sys.stdin.buffer:
        out = {"jsonrpc": "2.0", "id": None}
        try:
            req = json.loads(line)
            if "id" not in req:
                continue
            out["id"] = req["id"]
            out["result"] = reply(req["method"], req.get("params", {}))
        except Exception:
            out["error"] = {
                "code": -32601,
                "message": "Invalid request or unknown method",
            }
        print(json.dumps(out), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        serve()
    else:
        a = sys.argv[1]
        data = (
            call("export_game", {"target": a})
            if a in ("windows", "android")
            else call(a, {})
        )
        print(OUT / "view.png" if a == "preview" else data)
