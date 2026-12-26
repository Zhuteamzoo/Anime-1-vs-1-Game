#version 330 core
// A ring of light spreading out, thinner and fainter as it goes.
uniform vec4 u_rect;
uniform float u_done;  // 0 to 1
uniform float u_flat;  // how squashed it is; 1 is a full circle
uniform vec3 u_color;
uniform float u_alpha;
in vec2 v_uv;
out vec4 f_color;

void main() {
    vec2 at = floor(v_uv * u_rect.zw) + 0.5 - u_rect.zw * 0.5;
    at.y /= u_flat;
    float size = u_rect.z * 0.5 - 2.0;
    float radius = size * (1.0 - (1.0 - u_done) * (1.0 - u_done));
    float thick = 2.0 + 7.0 * (1.0 - u_done);
    float inside = radius - length(at);  // a sharp front with a soft tail
    if (inside < 0.0 || inside > thick * 2.5) discard;
    float light = inside < thick * 0.5 ? 1.0 : 0.45 * (1.0 - inside / (thick * 2.5));
    vec3 color = inside < thick * 0.25 ? mix(u_color, vec3(1.0), 0.7) : u_color;
    f_color = vec4(color, light * u_alpha * (1.0 - u_done * u_done));
}
