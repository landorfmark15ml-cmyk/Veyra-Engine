"""Veyra 0.1 • stdio only, project-local files. Python 3.10+."""

import base64, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GAME = ROOT / "runtime"
LEVEL = GAME / "level.json"
OUT = ROOT / "build"
VERSION = "0.1.0"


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


def run(action):
    OUT.mkdir(exist_ok=True)
    png = OUT / "view.png"
    args = [os.getenv("GODOT", "godot"), "--path", str(GAME), "--audio-driver", "Dummy"]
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
    require(proc.returncode == 0 and "ERROR:" not in log, log[-2200:] or "Godot failed")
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


def call(name, args):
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
    tool("read_scene", "Read the complete editable level and its revision."),
    tool(
        "write_scene",
        "Replace this level. Read first. XYZ in metres, Y up. block or decorative rock: pos,size,color; tree: pos,height; gem: pos,color. Six hex digits per color. light: altitude,azimuth,energy,tint,fog. Then run test.",
        revision={"type": "string"},
        scene={"type": "object"},
    ),
    tool("test", "Run headless spawn and physics validation."),
    tool(
        "preview",
        "Render one game frame as PNG. Requires display and GPU or software renderer.",
    ),
    tool(
        "export_game",
        "Export game with installed Godot templates. Android output requires signing.",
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
