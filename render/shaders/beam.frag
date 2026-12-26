#version 330 core
// The beam: white with a black core, and thin green, blue and red strands along its edges.
uniform vec4 u_rect;
uniform float u_half;  // half the height of the real hitbox, in pixels
uniform float u_time;
uniform float u_white;
in vec2 v_uv;
out vec4 f_color;

float random(vec2 p) {
    return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

void main() {
    vec2 at = floor(v_uv * u_rect.zw) + 0.5;
    float along = at.x;  // the vertex shader has already turned it round
    float across = at.y - u_rect.w * 0.5;
    float run = along - u_time * 620.0;
    float edge = u_half - 2.0 + 1.5 * sin(run * 0.11) + sin(run * 0.29);
    edge *= min(along / 14.0 + 0.45, 1.0);  // it swells out of the supernova
    float far = abs(across);
    for (int i = 0; i < 3; i++) {
        float line = (edge + 1.0) * sin(run * 0.045 + float(i) * 2.0944);
        if (abs(across - line) < 1.1) {
            f_color = vec4(vec3[3](vec3(0.25, 0.92, 0.48), vec3(0.32, 0.60, 1.0),
                                   vec3(1.0, 0.28, 0.30))[i], 1.0);
            return;
        }
    }
    if (far > edge) discard;
    float core = edge * (0.36 + 0.08 * sin(run * 0.17));
    float streak = step(0.80, random(vec2(floor(run / 22.0), floor(at.y))));
    float black = far < core ? 1.0 - streak * 0.6 : streak * 0.25;
    f_color = vec4(vec3(mix(u_white, 0.03, black)), 0.96);
}
