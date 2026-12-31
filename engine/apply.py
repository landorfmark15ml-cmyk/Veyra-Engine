"""Apply Veyra 0.2 source changes to a clean checkout of Godot 4.8-stable."""
import sys
from pathlib import Path

src = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
changes = {}

def edit(name, before, after, n=1):
    path = src / name
    text = changes.get(path) or path.read_text(encoding="utf-8")
    if text.count(before) != n:
        raise ValueError(f"Unexpected upstream source in {name}: {before}")
    changes[path] = text.replace(before, after)

edit("version.py", 'short_name = "godot"', 'short_name = "veyra"')
edit("version.py", 'name = "Godot Engine"', 'name = "Veyra Engine"')
gradle = "platform/android/java/editor/build.gradle"
for old, new in [
    ('applicationId "org.godotengine.editor.v4"', 'applicationId "org.veyraengine.editor"'),
    ('editorAppName: "Godot Engine 4"', 'editorAppName: "Veyra Engine"'),
    ('versionCode generateVersionCode()', 'versionCode 2'),
    ('versionName generateVersionName()', 'versionName "0.2.0"'),
    ('applicationIdSuffix ".release"', ''),
    ('manifestPlaceholders += [editorBuildSuffix: " (release)"]', ''),
]:
    edit(gradle, old, new)
edit("platform/android/java/editor/src/main/AndroidManifest.xml",
     '@mipmap/themed_icon', '@drawable/veyra_launcher', 3)
edit("platform/windows/godot_res.rc", '"CompanyName",            "Godot Engine"',
     '"CompanyName",            "Veyra Engine contributors"')

for header, impl, prefix, ns, classname, enum in [
    ("scene/resources/environment.h", "scene/resources/environment.cpp",
     "", "", "Environment", "ToneMapper"),
    ("servers/rendering/rendering_server_enums.h", "servers/rendering/rendering_server.cpp",
     "ENV_", "RSE::", "RenderingServer", "EnvironmentToneMapper"),
]:
    old = prefix + "TONE_MAPPER_AGX"
    new = prefix + "TONE_MAPPER_VEYRA"
    edit(header, old + ",", old + ",\n\t" + ("\t" if not prefix else "") + new + ",")
    binding = f"BIND_ENUM_CONSTANT({ns}{old});"
    edit(impl, binding, binding + "\n\t" + binding.replace(old, new))
    entry = f'<constant name="{old}" value="4" enum="{enum}">'
    edit("doc/classes/" + classname + ".xml", entry,
         entry.replace(old, new).replace('"4"', '"5"') +
         "\n\t\t\tVeyra SDR highlight compression. Preserves linear midtones below 0.65. Requires Veyra Engine.\n\t\t</constant>\n\t\t" + entry)
env = "scene/resources/environment.cpp"
edit(env, 'Filmic,ACES,AgX"', 'Filmic,ACES,AgX,Veyra"')
edit(env, "|| tone_mapper == TONE_MAPPER_AGX)", "|| tone_mapper == TONE_MAPPER_AGX || tone_mapper == TONE_MAPPER_VEYRA)")
edit("servers/rendering/storage/environment_storage.cpp",
     "if (env->tone_mapper == RSE::ENV_TONE_MAPPER_LINEAR) {",
     "if (env->tone_mapper == RSE::ENV_TONE_MAPPER_LINEAR || env->tone_mapper == RSE::ENV_TONE_MAPPER_VEYRA) {", 2)

curve = (here / "veyra.glsl").read_text(encoding="utf-8")
rd = "servers/rendering/renderer_rd/shaders/effects/"
for shader, field in [("drivers/gles3/shaders/tonemap_inc.glsl", "tonemapper"),
                      (rd + "tonemap.glsl", "params.tonemapper"),
                      (rd + "tonemap_mobile.glsl", None)]:
    edit(shader, "vec3 tonemap_agx(", curve + "vec3 tonemap_agx(")
    if field:
        edit(shader, "#define TONEMAPPER_AGX 4", "#define TONEMAPPER_AGX 4\n#define TONEMAPPER_VEYRA 5")
        edit(shader, "} else { // TONEMAPPER_AGX", "} else if (" + field +
             " == TONEMAPPER_VEYRA) {\n\t\treturn tonemap_veyra(color);\n\t} else { // TONEMAPPER_AGX")
    else:
        # Mobile uses one-hot specialization flags. The sixth mode uses the all-zero case.
        edit(shader, "} else { // tonemapper_agx\n\t\treturn tonemap_agx(color);",
             "} else if (tonemapper_agx) {\n\t\treturn tonemap_agx(color);\n\t} else {\n\t\treturn tonemap_veyra(color);")

for path, contents in changes.items():
    path.write_text(contents, encoding="utf-8", newline="\n")
for target, icon in [("platform/windows/godot.ico", "veyra.ico"),
                     ("main/app_icon.png", "veyra.png"),
                     ("platform/android/java/editor/src/main/res/drawable/veyra_launcher.png", "veyra.png")]:
    (src / target).write_bytes((here / icon).read_bytes())
print(f"Veyra Engine 0.2.0: patched {len(changes)} upstream files and installed icons")
