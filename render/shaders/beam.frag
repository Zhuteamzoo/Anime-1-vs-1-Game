#version 330 core
// The beam, from outside in: a soft glow of green, blue and red, a torn black edge, and a white
// core. Three colored strands wind around it and pale rings race along it.
uniform vec4 u_rect;
uniform float u_half;   // half the height of the real hitbox, in pixels
uniform float u_swell;  // how thick it is right now, 0 to 1
uniform float u_time;
uniform float u_white;
uniform bool u_rings;
in vec2 v_uv;
out vec4 f_color;

const vec3 COLORS[3] = vec3[3](vec3(0.20, 0.95, 0.48), vec3(0.26, 0.56, 1.0), vec3(1.0, 0.22, 0.30));

float random(vec2 p) {
    return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

float rough(float x, float seed) {
    float f = fract(x);
    return mix(random(vec2(floor(x), seed)), random(vec2(floor(x) + 1.0, seed)), f);
}

void main() {
    vec2 at = floor(v_uv * u_rect.zw) + 0.5;
    float along = at.x;  // the vertex shader has already turned it round
    float across = at.y - floor(u_rect.w * 0.5);
    float far = abs(across);
    float run = along - u_time * 900.0;
    float side = step(0.0, across);
    float open = min(along / 26.0 + (u_rings ? 0.55 : 0.0), 1.0) * u_swell;  // it swells out of the supernova
    float edge = (u_half + 1.0) * open;

    // Rings seen from the side, racing out and widening.
    if (u_rings) {
        for (int i = 0; i < 3; i++) {
            float go = fract(u_time * 2.1 + float(i) / 3.0);
            float tall = (u_half + 4.0 + 14.0 * go) * u_swell, wide = 3.0 + 5.0 * go;
            vec2 from = vec2(along - go * u_rect.z, across) / vec2(wide, tall);
            float ring = abs(length(from) - 1.0) * wide;
            bool nearer = from.x > 0.0;  // the far half passes behind the beam
            if (ring < 1.0 && (nearer || far > edge)) {
                f_color = vec4(vec3(0.92, 0.96, 1.0) * u_white, 0.85 * (1.0 - go * go));
                return;
            }
        }
    }
    for (int i = 0; i < 3; i++) {
        float phase = run * 0.036 + float(i) * 2.0944;
        float line = (edge + 2.5) * sin(phase);
        bool front = cos(phase) > -0.2;
        float thick = front ? 1.7 : 1.0;
        if (u_swell > 0.3 && abs(across - line) < thick && (front || far > edge * 0.6)) {
            f_color = vec4(front ? mix(COLORS[i], vec3(1.0), 0.15) : COLORS[i] * 0.7, 1.0);
            return;
        }
    }
    float torn = 3.5 * rough(run / 9.0, side) + 1.5 * rough(run / 3.0, side + 4.0);
    float skin = edge - torn * 0.6;
    if (far > skin) {
        float glow = 1.0 - (far - skin) / (12.0 * u_swell + 1.0);
        if (glow <= 0.0) discard;
        float hue = run * 0.012 + side * 1.5;
        vec3 share = pow(0.5 + 0.5 * cos(vec3(hue, hue - 2.0944, hue + 2.0944)), vec3(2.0));
        vec3 color = COLORS[0] * share.x + COLORS[1] * share.y + COLORS[2] * share.z;
        f_color = vec4(color, ceil(glow * glow * 5.0) / 5.0 * 0.55);
        return;
    }
    float core = skin * 0.62 - 2.0 * rough(run / 14.0, side + 8.0);
    if (far > core) {
        // Black, with threads of white torn through it.
        float thread = step(0.86, random(vec2(floor(run / 26.0), floor(at.y))));
        f_color = vec4(vec3(mix(0.02, u_white * 0.9, thread)), 1.0);
        return;
    }
    float dark = step(0.90, random(vec2(floor(run / 34.0), floor(at.y) + 40.0)));
    f_color = vec4(vec3(u_white * (1.0 - 0.45 * dark)), 1.0);
}
