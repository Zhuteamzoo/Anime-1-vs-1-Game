#version 330 core
// Event Horizon, back to front: the stage darkens, paint splashes over it and tears open, a
// tunnel of light streaks rushes past, and it ends at a black hole with a turning disk.
// Everything is above the floor and dimmer close to the fighters.
// The same hole, small and without the sky, also closes on whoever a Collapse Beam hits.
uniform int u_small;     // 0 for the whole power, 1 for a small hole, 2 for only what is in front of it
uniform float u_size;    // of the small hole, 0 to 1
uniform vec2 u_hole;     // its middle, on screen
uniform float u_floor;
uniform float u_splash;  // 0 to 1, darkening and then paint
uniform float u_open;    // 0 to 1, the tear, the tunnel and the arrival; 1 to 0 when closing
uniform bool u_closing;
uniform float u_time;
uniform float u_white;   // lower with reduced flashes
uniform vec2 u_origin;   // where the paint lands
uniform vec4 u_fighters; // x and y of each, on screen
out vec4 f_color;

const float TAU = 6.28318;
const float LENS = 248.0;     // pixels
const float SMALL = 27.0;     // how far off the small one is
const float NEAR = 14.0;      // how close we end up. The hole's own radius is 1.
const float BENDS = 13.0;     // light runs straight further out than this
const float DISK_IN = 2.5, DISK_OUT = 7.2;
const vec3 GREEN = vec3(0.16, 0.95, 0.46), BLUE = vec3(0.20, 0.48, 1.0), RED = vec3(1.0, 0.17, 0.27);

float random(vec2 p) {
    p = fract(p * vec2(0.1031, 0.1030));
    p += dot(p, p.yx + 33.33);
    return fract((p.x + p.y) * p.x * 43.7585);
}

float random3(vec3 p) {
    p = fract(p * vec3(0.1031, 0.1030, 0.0973));
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
}

// Random height at count points around a circle, joined by straight lines (sharp) or curves.
float around(float turn, float count, float seed, bool sharp) {
    float at = fract(turn) * count;
    float f = fract(at);
    float a = random(vec2(floor(at), seed));
    float b = random(vec2(mod(floor(at) + 1.0, count), seed));
    return mix(a, b, sharp ? f : f * f * (3.0 - 2.0 * f));
}

float turn_of(vec2 v) { return atan(v.y, v.x) / TAU + 0.5; }

// ---- Paint ----

// 0 for none, otherwise its brightness.
float paint(vec2 p, float spread) {
    vec2 away = p - u_origin;
    float turn = turn_of(away), r = length(away), reach = spread * 640.0;
    float fingers = pow(around(turn, 34.0, 2.0, false), 4.0) + 0.6 * pow(around(turn, 71.0, 4.0, false), 5.0);
    float edge = reach * (0.42 + 0.30 * around(turn, 11.0, 1.0, false) + 0.55 * fingers);
    if (r < edge) {
        // Thicker, and so shaded, just inside its edge.
        float lip = smoothstep(0.0, 7.0, edge - r);
        float ridges = 0.05 * step(0.72, around(turn, 120.0, 9.0, false));
        return 0.80 + 0.20 * lip - ridges;
    }
    // Drops flung ahead, stretched away from the middle.
    for (int i = 0; i < 2; i++) {
        float count = 40.0 + 32.0 * float(i);
        float lane = floor(turn * count);
        float at = reach * (0.75 + 0.9 * random(vec2(lane, 11.0 + float(i))));
        float size = 1.0 + 6.0 * pow(random(vec2(lane, 21.0 + float(i))), 3.0);
        vec2 from = vec2(r - at, (fract(turn * count) - 0.5) / count * TAU * r);
        if (length(from * vec2(0.45, 1.0)) < size) return 0.94;
    }
    return 0.0;
}

// ---- Tunnel ----

// Thin streaks on tubes of different widths. Depth is the tube's width over the distance from
// the middle, so every streak runs in true perspective: slow and faint far off, fast up close.
vec3 tunnel(vec2 p, float open) {
    vec3 color = vec3(0.004, 0.004, 0.014);
    float travel = 13.0 * open * (0.35 + 0.65 * open);
    for (int i = 0; i < 9; i++) {
        float tube = 34.0 + 30.0 * float(i) + 4.0 * float(i * i);
        vec2 away = p - u_hole;
        float z = tube / max(length(away), 2.0);
        // The tunnel curves away in the distance.
        away -= vec2(13.0, -8.0) * sin(open * 5.0) * min(z, 2.5) * 0.6;
        float r = max(length(away), 1.5);
        z = tube / r;
        float count = 22.0 + 7.0 * float(i);
        float turn = fract(turn_of(away) + 0.013 * z + 0.37 * float(i));
        float lane = floor(turn * count);
        float seed = float(i) * 17.0;
        float jitter = 0.5 + 0.7 * (random(vec2(lane, seed)) - 0.5);
        float aside = abs(fract(turn * count) - jitter) / count * TAU * r;
        float along = z * 0.75 + travel * (0.75 + 0.5 * random(vec2(lane, seed + 1.0)))
                    + 9.0 * random(vec2(lane, seed + 2.0));
        float piece = floor(along);
        float pick = random(vec2(lane + piece * 7.0, seed + 3.0));
        if (pick < 0.45) continue;
        float tail = 1.0 - fract(along);           // bright at the end nearest us
        float thick = clamp(1.1 / z, 0.55, 1.5);
        float line = 1.0 - smoothstep(thick * 0.6, thick, aside);
        float light = line * tail * tail * exp(-0.42 * z) * 1.7;
        float hue = random(vec2(lane + piece * 3.0, seed + 5.0));
        vec3 tint = hue < 0.40 ? vec3(0.86, 0.90, 1.0) : hue < 0.60 ? GREEN : hue < 0.82 ? BLUE : RED;
        color += light * tint;
    }
    return color * mix(0.35, 1.0, u_white);
}

// ---- Black hole ----

vec3 stars(vec3 d) {
    float s = sin(u_time * 0.012), k = cos(u_time * 0.012);
    d = vec3(k * d.x + s * d.z, d.y, k * d.z - s * d.x);
    vec3 color = vec3(0.010, 0.008, 0.026);
    float cloud = sin(d.x * 5.0 + 2.0 * sin(d.y * 4.0)) * sin(d.y * 7.0 + d.z * 3.0 + 1.0);
    color += max(cloud, 0.0) * mix(vec3(0.05, 0.015, 0.075), vec3(0.01, 0.04, 0.085), d.x + 0.5);
    for (int i = 0; i < 2; i++) {
        float grid = 17.0 + 16.0 * float(i);
        vec3 cell = floor(d * grid);
        float pick = random3(cell + 50.0);
        if (pick < 0.62) continue;
        vec3 at = normalize(cell + 0.25 + 0.5 * vec3(random3(cell + 61.0), random3(cell + 73.0),
                                                     random3(cell + 87.0)));
        float size = i == 0 ? 0.0050 : 0.0030;
        float light = 1.0 - smoothstep(size * 0.7, size * 1.3, distance(at, d));
        color += light * mix(vec3(0.70, 0.80, 1.0), vec3(1.0, 0.90, 0.78), fract(pick * 31.0))
                 * (i == 0 ? 0.95 : 0.55);
    }
    return color;
}

// Matter in the disk: threads that circle faster further in, in three colored arms.
vec4 disk(vec3 hit, vec3 side, vec3 ahead, vec3 light) {
    float r = length(hit);
    if (r < DISK_IN || r > DISK_OUT) return vec4(0.0);
    vec2 flat_ = vec2(dot(hit, side), dot(hit, ahead));
    float turn = turn_of(flat_);
    float ring = floor(r * 9.0);
    float threads = around(turn - u_time * 0.42 * pow(27.0 / ring, 1.5) + random(vec2(ring, 1.0)),
                           14.0, ring, false);
    float clumps = around(turn - u_time * 0.16 + 0.22 * r, 9.0, 3.0, false);
    float arm = TAU * (turn - u_time * 0.16) + 1.9 * log(r);
    vec3 share = pow(0.5 + 0.5 * cos(vec3(arm, arm - TAU / 3.0, arm + TAU / 3.0)), vec3(3.0));
    vec3 color = (GREEN * share.x + BLUE * share.y + RED * share.z) / (share.x + share.y + share.z);
    float hot = 1.0 - smoothstep(DISK_IN, DISK_IN + 1.3, r);
    color = mix(color, vec3(1.0, 0.96, 0.90), 0.60 * hot);
    // The side coming toward us is brighter.
    vec3 moving = normalize(side * -flat_.y + ahead * flat_.x);
    float toward = 1.0 - 0.45 * dot(moving, light);
    float edge = smoothstep(DISK_IN, DISK_IN + 0.25, r) * (1.0 - smoothstep(DISK_OUT - 2.2, DISK_OUT, r));
    float body = 0.30 + 0.95 * threads * threads + 0.35 * clumps;
    return vec4(color * body * toward * (1.15 + 0.8 * hot), edge * (0.45 + 0.5 * threads));
}

float cover;  // how much of what is behind the last space() is hidden

vec3 space(vec2 p, float distance_) {
    vec3 eye = vec3(0.0, 0.0, -distance_);
    vec3 v = normalize(vec3(p.x - u_hole.x, u_hole.y - p.y, LENS));
    // The disk leans to one side and we look down on it a little.
    vec3 normal = normalize(vec3(0.27, 0.94, -0.21));
    vec3 side = normalize(cross(normal, vec3(0.0, 0.0, 1.0)));
    vec3 ahead = cross(side, normal);

    vec3 spin = cross(eye, v);
    float h2 = dot(spin, spin);  // the square of how wide of the hole this ray was aimed
    vec3 color = vec3(0.0);
    float through = 1.0;
    bool lost = false;
    if (h2 < BENDS * BENDS) {
        vec3 x = eye + v * (distance_ * v.z - sqrt(BENDS * BENDS - h2));
        for (int i = 0; i < 72; i++) {
            float r = length(x);
            if (r < 1.02) { lost = true; break; }
            if (r > BENDS + 0.5) break;
            float hop = 0.13 * r;
            v -= 1.5 * h2 * x / (r * r * r * r * r) * hop;  // how gravity bends light
            vec3 next = x + v * hop;
            float a = dot(x, normal), b = dot(next, normal);
            if (a * b < 0.0 && through > 0.02) {
                vec3 hit = mix(x, next, a / (a - b));
                vec4 matter = disk(hit, side, ahead, normalize(v));
                if (u_small == 2 && hit.z > 0.0) matter = vec4(0.0);
                color += through * matter.a * matter.rgb;
                through *= 1.0 - matter.a;
            }
            x = next;
        }
    }
    // The thin ring of light that nearly fell in.
    float pixel = distance_ / LENS;
    float rim = 1.0 - smoothstep(0.35, 1.25, abs(sqrt(h2) - 2.64) / pixel);
    float halo = 0.16 * exp(-max(sqrt(h2) - 2.64, 0.0) * 1.3) * step(2.60, sqrt(h2));
    cover = u_small == 1 && (lost || rim > 0.5) ? 1.0 : 1.0 - through;
    if (u_small == 2) return color;
    if (u_small == 1) return color + through * rim * vec3(1.0, 0.96, 0.90) * mix(0.6, 1.0, u_white);
    if (!lost) color += through * (stars(normalize(v)) + halo * vec3(0.6, 0.7, 1.0));
    return color + through * rim * vec3(1.0, 0.96, 0.90) * mix(0.6, 1.0, u_white);
}

// ---- Together ----

// A little ordered dither, so smooth light sits with the pixel art.
vec3 pixelate(vec3 color, vec2 p) {
    ivec2 at = ivec2(p) & 3;
    const float GRID[16] = float[16](0., 8., 2., 10., 12., 4., 14., 6., 3., 11., 1., 9., 15., 7., 13., 5.);
    return floor(min(color, 1.0) * 40.0 + (GRID[at.y * 4 + at.x] + 0.5) / 16.0) / 40.0;
}

float quiet_near_fighters(vec2 p) {
    float near = min(length((p - u_fighters.xy) * vec2(1.0, 0.8)),
                     length((p - u_fighters.zw) * vec2(1.0, 0.8)));
    return mix(0.35, 1.0, smoothstep(22.0, 72.0, near));
}

void main() {
    vec2 p = floor(vec2(gl_FragCoord.x, 270.0 - gl_FragCoord.y)) + 0.5;
    if (u_small > 0) {
        float off = SMALL / max(u_size, 0.05);
        if (length(p - u_hole) > 8.5 * LENS / off) discard;
        vec3 color = space(p, off);
        if (cover < 0.03) discard;
        f_color = vec4(pixelate(color / cover, p), cover);
        return;
    }
    float dark = u_closing ? u_open : smoothstep(0.0, 0.22, u_splash);
    vec4 stage = vec4(0.0, 0.0, 0.02, 0.62 * dark);
    if (p.y > u_floor) {
        f_color = stage;
        return;
    }
    vec2 away = p - u_hole;
    float r = length(away);

    if (u_closing) {
        // Everything falls into the hole, faster and faster.
        float size = 1.0 - pow(1.0 - u_open, 2.2);
        float edge = 300.0 * size;
        if (r > edge) {
            f_color = stage;
            return;
        }
        vec3 color = space(u_hole + away / max(size, 0.12), NEAR);
        color += (1.0 - smoothstep(0.0, 3.0, edge - r)) * u_white * (1.0 - u_open);
        f_color = vec4(pixelate(color, p) * quiet_near_fighters(p), 1.0);
        return;
    }

    // The tear: a long jagged slit that is pulled wide open.
    float along = dot(away, vec2(0.93, -0.37)), across = dot(away, vec2(0.37, 0.93));
    float pull = u_open / 0.34;
    vec2 gap = vec2(330.0 * sqrt(min(pull, 1.0)), 300.0 * pull * pull) + 0.001;
    float turn = turn_of(vec2(along / gap.x, across / gap.y));
    float jag = 0.72 + 0.34 * around(turn, 26.0, 5.0, true) + 0.16 * around(turn, 61.0, 6.0, true);
    float torn = jag - length(vec2(along, across) / gap);
    if (u_open > 0.0 && (pull >= 1.4 || torn > 0.0)) {
        float arrive = smoothstep(0.58, 0.96, u_open);
        vec3 color = vec3(0.0);
        if (arrive < 1.0) color += tunnel(p, u_open) * (1.0 - arrive);
        if (arrive > 0.0) color += space(p, NEAR + 75.0 * pow(1.0 - arrive, 2.0)) * arrive;
        f_color = vec4(pixelate(color, p) * quiet_near_fighters(p), 1.0);
        return;
    }
    float landed = max(u_splash - 0.18, 0.0) / 0.82;
    float thick = landed > 0.0 ? paint(p, landed * (0.5 + 0.9 * landed)) : 0.0;
    if (thick <= 0.0) {
        f_color = stage;
        return;
    }
    // Curled, shaded paper along the tear.
    if (u_open > 0.0 && torn > -0.10) thick *= torn > -0.035 ? 1.0 : 0.72;
    f_color = vec4(vec3(1.0, 0.985, 0.96) * thick * u_white, 1.0);
}
