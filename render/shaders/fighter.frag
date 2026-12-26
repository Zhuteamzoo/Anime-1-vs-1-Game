#version 330 core
uniform sampler2D u_image;
uniform float u_alpha;
in vec2 v_uv;
out vec4 f_color;

void main() {
    f_color = texture(u_image, v_uv);
    if (f_color.a == 0.0) discard;
    f_color.a *= u_alpha;
}
