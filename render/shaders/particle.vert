#version 330 core
uniform vec2 u_game_size;
in vec2 in_position;
in float in_size;
in vec4 in_color;
out vec4 v_color;

void main() {
    vec2 clip = (floor(in_position) + 0.5 * in_size) / u_game_size * 2.0 - 1.0;
    gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);
    gl_PointSize = in_size;
    v_color = in_color;
}
