#version 330 core
// Event Horizon: a splash of white paint, then a black hole that opens into a tunnel of
// green, blue and red ribbons. Only above the floor, and dimmer close to the fighters.
uniform float u_floor;
uniform float u_splash;  // 0 to 1, the paint spreading
uniform float u_open;    // 0 to 1, the tunnel opening
uniform bool u_closing;
uniform float u_time;
uniform float u_white;   // lower with reduced flashes
uniform vec2 u_origin;   // where the splash lands
uniform vec4 u_fighters; // x and y of each, on screen
out vec4 f_color;

const vec2 HOLE = vec2(240.0, 104.0);

float random(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float ring_noise(float turn, float count, float seed) {
    float at = turn * count;
    float f = fract(at);
    float a = random(vec2(mod(floor(at), count), seed));
    float b = random(vec2(mod(floor(at) + 1.0, count), seed));
    return mix(a, b, f * f * (3.0 - 2.0 * f));
}

float paint(vec2 p, float reach) {
    vec2 away = p - u_origin;
    float turn = atan(away.y, away.x) / 6.28318 + 0.5;
    float r = length(away);
    float rough = 0.55 * ring_noise(turn, 9.0, 1.0) + 0.30 * ring_noise(turn, 23.0, 2.0);
    if (r < reach * (0.55 + rough)) return 1.0;
    // Drops thrown ahead of the edge.
    vec2 cell = floor(p / 22.0);
    vec2 middle = (cell + 0.25 + 0.5 * vec2(random(cell), random(cell + 7.0))) * 22.0;
    float size = 7.0 * random(cell + 3.0);
    float ahead = length(middle - u_origin);
    return length(p - middle) < size && ahead < reach * 1.7 && ahead > reach * 0.4 ? 1.0 : 0.0;
}

vec3 tunnel(vec2 p) {
    vec2 away = (p - HOLE) * vec2(1.0, 1.25);
    float r = max(length(away), 0.5);
    float turn = atan(away.y, away.x);
    float depth = log(r / 24.0);  // even steps look like equal distances down the tunnel
    vec3 color = vec3(0.015, 0.01, 0.03);
    // Far-off stars being drawn in.
    vec2 cell = vec2(floor((turn + 3.1416) * 14.0), floor((depth + u_time * 0.35) * 9.0));
    if (random(cell) > 0.955) color += 0.35 * smoothstep(0.1, 1.2, depth);
    const vec3 RIBBONS[3] =
        vec3[3](vec3(0.10, 0.62, 0.32), vec3(0.14, 0.34, 0.80), vec3(0.74, 0.10, 0.20));
    for (int i = 0; i < 3; i++) {
        float lane = turn * 2.0 + depth * 2.3 + u_time * 1.3 + float(i) * 2.0944;
        lane += 0.35 * sin(depth * 4.0 - u_time * 1.7 + float(i));
        float band = 0.5 + 0.5 * cos(lane);
        float body = smoothstep(0.80, 0.96, band);
        float thread = smoothstep(0.985, 0.998, band);
        float strands = 0.75 + 0.25 * sin(lane * 18.0 + depth * 6.0);
        color += RIBBONS[i] * (floor(body * strands * 5.0) / 5.0 + 0.35 * thread);
    }
    color *= smoothstep(0.05, 0.9, depth);  // swallowed by the hole
    float rim = 1.0 - smoothstep(0.0, 2.2, abs(r - 25.0));
    color += rim * vec3(0.75, 0.72, 0.68) * u_white;
    return r < 24.0 ? vec3(0.0) : color;
}

void main() {
    vec2 p = floor(vec2(gl_FragCoord.x, 270.0 - gl_FragCoord.y)) + 0.5;
    if (p.y > u_floor) {
        f_color = vec4(0.0, 0.0, 0.02, 0.45 * max(u_open, u_splash * 0.5));
        return;
    }
    vec3 color = tunnel(p);
    // Calmer right behind the fighters.
    float near = min(length((p - u_fighters.xy) * vec2(1.0, 0.8)),
                     length((p - u_fighters.zw) * vec2(1.0, 0.8)));
    color *= mix(0.40, 0.85, smoothstep(24.0, 80.0, near));
    if (u_closing) {
        f_color = vec4(color, u_open);
        return;
    }
    vec2 away = p - HOLE;
    float turn = atan(away.y, away.x) / 6.28318 + 0.5;
    float ragged = 0.75 + 0.5 * ring_noise(turn + u_time * 0.05, 15.0, 5.0);
    float eased = u_open * u_open * (3.0 - 2.0 * u_open);
    if (u_open >= 1.0 || length(away) < eased * 420.0 * ragged) {
        f_color = vec4(color, 1.0);
        return;
    }
    float spread = u_splash * (0.45 + 0.55 * u_splash);
    if (paint(p, spread * 700.0) < 0.5) discard;
    float grain = 0.94 + 0.06 * step(0.5, random(floor(p / vec2(9.0, 3.0))));
    f_color = vec4(vec3(u_white * grain) * vec3(1.0, 0.99, 0.97), 1.0);
}
