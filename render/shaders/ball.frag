#version 330 core
// A round ball of magic with a soft halo, a swirl inside and a bright spot.
uniform vec4 u_rect;
uniform float u_radius;
uniform vec3 u_color;
uniform float u_alpha;
uniform float u_time;
in vec2 v_uv;
out vec4 f_color;

void main() {
    vec2 at = floor(v_uv * u_rect.zw) + 0.5 - u_rect.zw * 0.5;
    float out_ = length(at) / u_radius;
    if (out_ > 1.0) {
        float halo = max(1.0 - (out_ - 1.0) / 0.9, 0.0);
        f_color = vec4(u_color, ceil(halo * 3.0) / 3.0 * 0.35 * u_alpha);
        return;
    }
    float light = (at.x * 0.5 - at.y * 0.8) / u_radius;
    float swirl = sin(atan(at.y, at.x) * 2.0 + out_ * 5.0 - u_time * 9.0);
    vec3 color = u_color * (0.62 + 0.18 * step(0.3, swirl));
    if (light > 0.05) color = mix(u_color, vec3(1.0), 0.12 + 0.18 * step(0.3, swirl));
    if (length(at - vec2(0.35, -0.4) * u_radius) < u_radius * 0.28) color = vec3(1.0, 0.97, 0.94);
    if (out_ > 0.86) color *= 0.55;
    f_color = vec4(color, u_alpha);
}
