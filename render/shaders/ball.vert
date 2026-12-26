#version 330 core
// Places many balls in one go, each with its own size, color and clock.
uniform vec2 u_target;
in vec4 in_rect;  // left, top, width, height
in float in_radius;
in vec3 in_color;
in float in_alpha;
in float in_time;
out vec2 v_uv;
flat out vec4 v_rect;
flat out float v_radius;
flat out vec3 v_color;
flat out float v_alpha;
flat out float v_time;

void main() {
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    vec2 pixel = in_rect.xy + corner * in_rect.zw;
    v_uv = corner;
    v_rect = in_rect;
    v_radius = in_radius;
    v_color = in_color;
    v_alpha = in_alpha;
    v_time = in_time;
    vec2 clip = pixel / u_target * 2.0 - 1.0;
    gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);
}
