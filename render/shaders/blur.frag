#version 330 core
uniform sampler2D u_image;
uniform vec2 u_step;
in vec2 v_uv;
out vec4 f_color;

void main() {
    vec3 total = vec3(0.0);
    float weights = 0.0;
    for (int i = -8; i <= 8; i++) {
        float w = exp(-float(i * i) / 24.0);
        total += texture(u_image, v_uv + u_step * float(i)).rgb * w;
        weights += w;
    }
    f_color = vec4(total / weights, 1.0);
}
