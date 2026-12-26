#version 330 core
// A black-and-white supernova: a black heart with jagged white and black rays.
uniform vec4 u_rect;
uniform float u_radius;
uniform float u_time;
uniform float u_white;  // lower with reduced flashes
in vec2 v_uv;
out vec4 f_color;

float random(float n) {
    return fract(sin(n * 91.7) * 43758.5453);
}

void main() {
    vec2 at = floor(v_uv * u_rect.zw) + 0.5 - u_rect.zw * 0.5;
    float r = length(at);
    float turn = atan(at.y, at.x) / 6.28318 + 0.5;
    float ray = floor(turn * 28.0);
    float beat = floor(u_time * 14.0);
    float reach = u_radius * (0.75 + 0.75 * random(ray + beat * 31.0));
    float inside = abs(fract(turn * 28.0) - 0.5) * 2.0;
    float edge = mix(reach, u_radius * 0.7, inside);
    if (r > edge) {
        // One thin ring running ahead of the rays.
        if (abs(r - u_radius * 1.45) < 0.8 && random(ray) > 0.35) {
            f_color = vec4(vec3(u_white), 0.7);
            return;
        }
        discard;
    }
    float black = step(r, u_radius * 0.42);
    if (mod(ray, 4.0) == 0.0 && r > u_radius * 0.55) black = 1.0;
    f_color = vec4(vec3(mix(u_white, 0.02, black)), 1.0);
}
