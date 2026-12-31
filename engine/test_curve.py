"""Run the patched GLSL functions against a CPU reference with ModernGL + EGL."""
import struct
import sys
from pathlib import Path

import moderngl as gl


def reference(rgb):
    rgb = [max(0, x) for x in rgb]
    peak = max(rgb)
    if peak <= 0.65:
        return rgb
    white = 1 - 0.35 ** 2 / (peak - 0.30)
    t = max(0, min(1, (peak - 1.5) / 4.5))
    loss = 0.2 * t * t * (3 - 2 * t)
    return [white * (loss + (1 - loss) * x / peak) for x in rgb]


def body(shader):
    source = shader.read_text(encoding="utf-8")
    if shader.name == "tonemap_inc.glsl":
        return "#define APPLY_TONEMAPPING\n" + source
    start = source.index("vec3 tonemap_reinhard(")
    end = source.index("\n}", source.index("vec3 apply_tonemapping(")) + 2
    flags = ""
    if "mobile" in shader.name:
        flags = "\n".join(f"const bool tonemapper_{mode} = false;"
                          for mode in ["linear", "reinhard", "filmic", "aces", "agx"])
    return """
struct Params { uint tonemapper; float output_max_value; vec4 tonemapper_params; };
const Params params = Params(5u, 1.0, vec4(1.0));
""" + flags + "\n" + source[start:end]


ctx = gl.create_standalone_context(backend="egl", require=430)
print(ctx.info["GL_RENDERER"])
root = Path(sys.argv[1])
effects = root / "servers/rendering/renderer_rd/shaders/effects"
samples = [(-1, 0, 0.18), (0, 0, 0), (0.65, 0.3, 0.05), (65504, 128, 1)]
samples += [(i / 128, i / 512, i / 256) for i in range(2048)]
buf = ctx.buffer(b"".join(struct.pack("4f", *rgb, 1) for rgb in samples))
out = ctx.buffer(reserve=buf.size)
buf.bind_to_storage_buffer(1)
out.bind_to_storage_buffer(2)
ubo = ctx.buffer(struct.pack("fi", 1.0, 5) + bytes(56))
ubo.bind_to_uniform_block(0)
for path in [root / "drivers/gles3/shaders/tonemap_inc.glsl",
             effects / "tonemap.glsl", effects / "tonemap_mobile.glsl"]:
    shader = ctx.compute_shader("#version 450\n" + body(path) + """
layout(local_size_x = 1) in;
layout(std430, binding = 1) readonly buffer InData { vec4 src[]; };
layout(std430, binding = 2) writeonly buffer OutData { vec4 dst[]; };
void main() {
    uint i = gl_GlobalInvocationID.x;
    dst[i] = vec4(apply_tonemapping(src[i].rgb), 1);
}
""")
    shader.run(group_x=len(samples))
    ctx.memory_barrier()
    results = list(struct.iter_unpack("4f", out.read()))
    for sample, actual in zip(samples, results):
        expected = reference(sample)
        assert all(abs(a-b) < 2e-6 for a, b in zip(actual, expected)), (sample, actual, expected)
    print(path.name, len(samples), "PASS")
