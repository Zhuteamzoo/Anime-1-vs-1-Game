#version 330 core
uniform float u_floor;
uniform float u_camera;  // left edge of the view on the stage
out vec4 f_color;

void main() {
    vec2 p = floor(vec2(gl_FragCoord.x, 270.0 - gl_FragCoord.y));
    float stage_x = p.x + u_camera;
    vec3 color;
    if (p.y < u_floor) {
        // Banded dusk sky with two rows of blocky hills.
        float band = floor(p.y / 18.0) / 13.0;
        color = mix(vec3(0.07, 0.07, 0.18), vec3(0.30, 0.16, 0.34), band);
        float column = floor(stage_x / 24.0);
        float far_hill = 168.0 + 14.0 * sin(column * 1.7) + 8.0 * sin(column * 0.6);
        float near_hill = 200.0 + 10.0 * sin(column * 2.3 + 1.0);
        if (p.y > far_hill) color = vec3(0.13, 0.10, 0.24);
        if (p.y > near_hill) color = vec3(0.09, 0.07, 0.17);
    } else {
        float edge = p.y < u_floor + 2.0 ? 1.0 : 0.0;
        float tile = mod(floor(stage_x / 16.0) + floor((p.y - u_floor) / 8.0), 2.0);
        color = mix(vec3(0.14, 0.13, 0.22), vec3(0.17, 0.16, 0.26), tile);
        color = mix(color, vec3(0.38, 0.36, 0.50), edge);
    }
    f_color = vec4(color, 1.0);
}
