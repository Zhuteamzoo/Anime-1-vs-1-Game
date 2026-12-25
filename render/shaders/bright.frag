#version 330 core
// Keeps only the bright parts of the scene, which then become the glow.
uniform sampler2D u_scene;
in vec2 v_uv;
out vec4 f_color;

void main() {
    // Average four pixels so single-pixel sparks do not flicker at half size.
    vec2 texel = 0.5 / vec2(textureSize(u_scene, 0));
    vec3 color = vec3(0.0);
    for (int i = 0; i < 4; i++) {
        vec2 offset = vec2(float(i & 1), float(i >> 1)) * 2.0 - 1.0;
        vec3 s = texture(u_scene, v_uv + offset * texel).rgb;
        color += s * smoothstep(0.55, 0.85, max(s.r, max(s.g, s.b)));
    }
    f_color = vec4(color * 0.25, 1.0);
}
