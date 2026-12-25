# GLSL, WGSL and Godot shading language mapping

Read this when porting a shader between dialects. Translate structure first (inputs, outputs,
uniforms), then built-ins, then the math, then fix coordinate conventions last.

## Types

| GLSL | WGSL | Godot |
|---|---|---|
| `float` | `f32` | `float` |
| `int` / `uint` | `i32` / `u32` | `int` / `uint` |
| `vec2` `vec3` `vec4` | `vec2f` `vec3f` `vec4f` (`vec2<f32>`) | `vec2` `vec3` `vec4` |
| `ivec2` | `vec2i` | `ivec2` |
| `mat4` | `mat4x4f` | `mat4` |
| `sampler2D` | `texture_2d<f32>` + `sampler` (two bindings) | `sampler2D` with hints (`: source_color`, `: hint_normal`) |
| `bool` uniforms | Not allowed in uniform buffers; use `u32` | `bool` |

WGSL has no implicit conversions: `1` is an integer literal; write `1.0` for floats and wrap
with `f32(i)` when mixing.

## Declarations

| Concept | GLSL ES 3.00 | WGSL | Godot |
|---|---|---|---|
| Uniform value | `uniform float uTime;` | Field in a struct bound as `var<uniform>` | `uniform float speed = 1.0;` (default allowed) |
| Vertex input | `in vec3 position;` | `@location(0) position: vec3f` parameter | Built-in `VERTEX` |
| Varying | `out vec2 vUv;` / `in vec2 vUv;` | Struct field `@location(0) uv: vec2f` | `varying vec2 v_uv;` |
| Fragment output | `out vec4 fragColor;` | Return `@location(0) vec4f` | Write `COLOR` (canvas_item) or `ALBEDO`, `ALPHA` (spatial) |
| Clip position | `gl_Position` | Return field `@builtin(position)` | Engine computes; modify `VERTEX` |
| Pixel coordinate | `gl_FragCoord` | `@builtin(position)` input in fragment | `FRAGCOORD` |
| Vertex index | `gl_VertexID` | `@builtin(vertex_index)` | `VERTEX_ID` |
| Constants | `const float PI = 3.14159;` | `const PI: f32 = 3.14159;` | `const float PI = 3.14159;` |
| Mutable local | `float x = 1.0;` | `var x = 1.0;` (`let` is immutable) | `float x = 1.0;` |

## Functions

| GLSL | WGSL | Notes |
|---|---|---|
| `texture(s, uv)` | `textureSample(t, s, uv)` | WGSL requires uniform control flow |
| `textureLod(s, uv, l)` | `textureSampleLevel(t, s, uv, l)` | Allowed in non-uniform flow |
| `texelFetch(s, ivec2, 0)` | `textureLoad(t, vec2i, 0)` | No sampler needed |
| `mix` | `mix` | Same |
| `fract`, `floor`, `clamp`, `smoothstep`, `step` | Same names | Same semantics |
| `mod(x, y)` | `x - y * floor(x / y)` | WGSL `%` truncates toward zero, unlike GLSL `mod` for negatives |
| `atan(y, x)` | `atan2(y, x)` | |
| `inversesqrt` | `inverseSqrt` | |
| `dFdx`, `dFdy`, `fwidth` | `dpdx`, `dpdy`, `fwidth` | Uniform control flow in WGSL |
| `lessThan(a, b)` | `a < b` (component-wise vector of bool) | |
| `isnan` | No built-in; test `x != x` | Optimisers may remove it; prefer clamping inputs |

Godot uses GLSL function names (`texture`, `mix`, `mod`, `fract`), so most math ports directly.

## Built-in uniforms

| Shadertoy | Three.js (you provide) | Godot | WGSL |
|---|---|---|---|
| `iTime` | `uniform float uTime` updated per frame | `TIME` | Field in your uniform struct |
| `iResolution` | `uniform vec2 uResolution` | `SCREEN_PIXEL_SIZE` (1 / size) or `textureSize` | Field in your uniform struct |
| `fragCoord` | `gl_FragCoord.xy` | `FRAGCOORD.xy` | `@builtin(position)` .xy |
| `iChannel0` | `uniform sampler2D uChannel0` | `uniform sampler2D tex` | `texture_2d<f32>` + `sampler` |
| `iMouse` | `uniform vec4 uMouse` | Uniform you set from script | Uniform field |

Shadertoy wrapper for GLSL ES 3.00:

```glsl
#version 300 es
precision highp float;
uniform float iTime;
uniform vec3 iResolution;
out vec4 fragColor;
void mainImage(out vec4 c, in vec2 fragCoord);   // paste the Shadertoy body below
void main() { mainImage(fragColor, gl_FragCoord.xy); }
```

## Coordinate conventions

| Item | OpenGL / WebGL | WebGPU / Vulkan / D3D / Metal | Godot |
|---|---|---|---|
| NDC y | Up | Up | Engine handles |
| Clip-space depth | -1 to 1 | 0 to 1 | Engine handles (reverse-Z in 4.3+ on supported renderers) |
| Texture v = 0 | Bottom row | Top row | Top (Godot `UV` origin is top-left) |
| Framebuffer origin (`gl_FragCoord` / position) | Bottom-left | Top-left | `FRAGCOORD` top-left |

Projection matrices built for GL depth range are wrong in WebGPU without a correction; math
libraries usually offer a zero-to-one variant (for example `mat4.perspectiveZO` in gl-matrix).

## Uniform buffer alignment (WGSL and std140)

| Type | Size | Alignment |
|---|---|---|
| `f32`, `i32`, `u32` | 4 | 4 |
| `vec2f` | 8 | 8 |
| `vec3f` | 12 | 16 |
| `vec4f` | 16 | 16 |
| `mat4x4f` | 64 | 16 |
| Array element in a uniform buffer | Rounded up to 16 bytes stride | 16 |
| Struct | Rounded to multiple of its largest alignment | Largest member alignment |

Example: `struct { a: vec3f, b: f32 }` packs into 16 bytes (`b` fills the vec3 padding), but
`struct { a: f32, b: vec3f }` takes 32 bytes (`b` starts at offset 16). Mirror the layout on
the CPU with a `Float32Array` and explicit offsets, or use a layout helper library.
