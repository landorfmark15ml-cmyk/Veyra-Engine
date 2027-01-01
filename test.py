import json, os, sys, tempfile, shutil, subprocess
from pathlib import Path
from contextlib import closing

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    shutil.copy("veyra.py", path)
    shutil.copytree(
        "runtime", path / "runtime", ignore=shutil.ignore_patterns(".godot")
    )
    from veyra import editor
    with subprocess.Popen(
        [sys.executable, "veyra.py"],
        cwd=path,
        env=dict(os.environ, VEYRA_ENGINE=editor()),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as p:

        def rpc(method, **params):
            p.stdin.write(
                json.dumps(dict(jsonrpc="2.0", id=5, method=method, params=params))
                + "\n"
            )
            p.stdin.flush()
            return json.loads(p.stdout.readline())["result"]

        def call(name, **args):
            return rpc("tools/call", name=name, arguments=args)

        try:
            assert (
                rpc("initialize", protocolVersion="2025-06-18")["serverInfo"]["name"]
                == "veyra"
            )
            tools = {item["name"] for item in rpc("tools/list")["tools"]}
            assert "test_riga" in tools and len(tools) == 7
            assert call("test_riga", path="untrusted.exe")["isError"]
            if os.environ.get("VEYRA_RIGA"):
                result = call("test_riga")
                assert not result.get("isError"), result
                report = json.loads(result["content"][0]["text"])
                assert report["status"] == "PASS" and report["version"] == "1.2"
                print("PASS Riga via MCP", report)
            else:
                assert call("test_riga")["isError"]
                (path / "Riga-Latest-1.2.exe").write_bytes(b"invalid game")
                assert "Expected official Riga" in call("test_riga")["content"][0]["text"]
            for dim in ("2D", "3D"):
                project = dict(name_of_project="Test" + dim, dimension=dim)
                assert not call("create_project", **project).get("isError")
                assert call("create_project", **project)["isError"]
                directory = path / "projects" / ("Test" + dim)
                assert (directory / "project.godot").is_file()
                subprocess.run([editor(), "--path", str(directory), "--headless", "--quit"],
                               check=True, timeout=60)
            assert call("create_project", name_of_project="../bad", dimension="3D")["isError"]
            start = json.loads(call("read_scene")["content"][0]["text"])
            start["scene"]["objects"].append(
                {"kind": "rock", "size": [3, 2, 4], "pos": [7, -1, 1]}
            )
            start["scene"]["light"]["altitude"] = 38
            assert not call("write_scene", **start).get("isError")
            assert call("write_scene", **start)["isError"]
            result = call("test")
            print(result)
            assert "VEYRA PASS" in result["content"][0]["text"]
            current = json.loads(call("read_scene")["content"][0]["text"])
            current["scene"]["objects"][0]["size"] = [-1, 1, 1]
            assert call("write_scene", **current)["isError"]
            print("PASS stdio edit, conflict, invalid object, headless simulation")
        finally:
            p.stdin.close()
