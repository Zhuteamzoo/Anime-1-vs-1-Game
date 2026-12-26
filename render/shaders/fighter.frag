#version 330 core
// One picture, which can be warmed, turned white for a moment, or given a bright outline.
uniform sampler2D u_image;
uniform vec4 u_source;
uniform float u_alpha;
uniform vec4 u_tint;     // colour and how much of it
uniform vec4 u_outline;  // colour, and 0 for none
in vec2 v_uv;
out vec4 f_color;

float solid(ivec2 at) {
    ivec2 low = ivec2(u_source.xy);
    if (any(lessThan(at, low)) || any(greaterThanEqual(at, low + ivec2(u_source.zw)))) return 0.0;
    return texelFetch(u_image, at, 0).a;
}

void main() {
    ivec2 at = ivec2(v_uv * vec2(textureSize(u_image, 0)));
    f_color = texelFetch(u_image, at, 0);
    if (f_color.a == 0.0) {
        float beside = solid(at + ivec2(1, 0)) + solid(at - ivec2(1, 0)) + solid(at + ivec2(0, 1))
                     + solid(at - ivec2(0, 1));
        if (u_outline.a == 0.0 || beside == 0.0) discard;
        f_color = u_outline;
        return;
    }
    f_color.rgb = mix(f_color.rgb, u_tint.rgb, u_tint.a);
    f_color.a *= u_alpha;
}
