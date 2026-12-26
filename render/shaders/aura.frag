#version 330 core
// Thin wisps that climb from the fighter's own outline, and a few drifting flecks.
// Uses the same frame of the same sheet as the fighter who is then drawn on top.
uniform sampler2D u_image;
uniform vec4 u_source;
uniform float u_anchor;  // canvas column of his middle
uniform float u_floor;   // canvas row of the floor
uniform float u_height;  // how tall he is in this pose
uniform float u_alpha;
uniform float u_rise;    // pixels the wisps climb
uniform float u_level;
uniform float u_time;
in vec2 v_uv;
out vec4 f_color;

const int LONGEST = 34;
const int FLECKS = 9;
const vec3 FLECK_COLORS[3] =
    vec3[3](vec3(0.35, 0.95, 0.55), vec3(0.40, 0.65, 1.00), vec3(1.00, 0.38, 0.36));

float random(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float low = mix(random(i), random(i + vec2(1, 0)), f.x);
    float high = mix(random(i + vec2(0, 1)), random(i + vec2(1, 1)), f.x);
    return mix(low, high, f.y);
}

bool body(vec2 at) {
    if (at.x < 0.0 || at.y < 0.0 || at.x >= u_source.z || at.y >= u_source.w) return false;
    return texelFetch(u_image, ivec2(u_source.xy + at), 0).a > 0.0;
}

void main() {
    vec2 at = floor(v_uv * vec2(textureSize(u_image, 0)) - u_source.xy) + 0.5;
    float across = at.x - u_anchor;

    // How far below is his outline? The path bends, so the wisps sway as they climb.
    float below = 0.0;
    for (int i = 1; i <= LONGEST && float(i) <= u_rise; i++) {
        float bend = sin(float(i) * 0.22 - u_time * 2.6 + at.x * 0.1) * float(i) * 0.13;
        if (body(vec2(at.x + bend, at.y + float(i)))) {
            below = float(i);
            break;
        }
    }
    float strength = 0.0;
    if (below > 0.0) {
        float climbed = below / u_rise;
        float strand = noise(vec2(at.x * 0.42, (at.y + u_time * 34.0) * 0.075));
        strength = smoothstep(0.30 + 0.45 * climbed, 0.62 + 0.30 * climbed, strand);
        strength *= 1.0 - climbed * climbed;
        // Nothing trails from a fist or foot, where it could pass for an attack.
        strength *= 1.0 - smoothstep(9.0, 14.0, abs(across));
        strength = ceil(strength * 4.0) / 4.0;  // flat steps, like the rest of the pixel art
    }
    vec3 color = mix(vec3(0.50, 0.03, 0.13), vec3(0.96, 0.16, 0.27), strength);

    float count = 3.0 + 6.0 * u_level;
    for (int i = 0; i < FLECKS && float(i) < count; i++) {
        float seed = float(i) * 7.31;
        float turn = u_time * (0.30 + 0.20 * random(vec2(seed, 1.0))) + random(vec2(seed, 2.0));
        float life = fract(turn);
        float lap = floor(turn);
        float x = (random(vec2(seed, lap)) - 0.5) * 30.0 + 2.0 * sin(life * 6.0 + seed);
        float y = u_height * (0.25 + 0.75 * random(vec2(lap, seed))) + life * (8.0 + u_rise);
        vec2 gap = abs(at - vec2(u_anchor + floor(x) + 0.5, u_floor - floor(y) - 0.5));
        if (max(gap.x, gap.y) < 0.6) {
            color = FLECK_COLORS[i % 3];
            strength = max(strength, sin(life * 3.14159));
        }
    }
    if (strength <= 0.0) discard;
    f_color = vec4(color, strength * u_alpha);
}
