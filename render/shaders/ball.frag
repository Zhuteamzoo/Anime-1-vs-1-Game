#version 330 core
// A round ball of magic with a soft halo, currents inside and a hot heart.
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
    // A hot heart, up and to one side, cooling in bands toward a dark rim, with two bright
    // currents winding through it.
    float heat = 1.0 - length(at - vec2(0.22, -0.26) * u_radius) / (u_radius * 1.25);
    float current = sin(atan(at.y, at.x) * 2.0 + out_ * 6.5 - u_time * 9.0);
    heat += 0.16 * smoothstep(0.35, 0.8, current) * smoothstep(0.1, 0.5, out_);
    heat = floor(clamp(heat, 0.0, 1.0) * 7.0 + 0.5) / 7.0;
    vec3 color = u_color * (0.42 + 0.95 * heat);
    color = mix(color, vec3(1.0, 0.97, 0.94), smoothstep(0.62, 1.0, heat));
    if (out_ > 0.90) color = mix(u_color, vec3(1.0), 0.25);  // a thin lit edge
    f_color = vec4(color, u_alpha);
}
