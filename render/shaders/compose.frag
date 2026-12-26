#version 330 core
// Bends the picture around each shockwave ring, then adds the glow.
uniform sampler2D u_scene;
uniform sampler2D u_glow;
uniform float u_glow_strength;
uniform vec2 u_shake;  // the camera knocked aside, in game pixels
uniform vec4 u_waves[4];  // x, y, radius, strength in game pixels
in vec2 v_uv;
out vec4 f_color;

const float RING_WIDTH = 22.0;

void main() {
    vec2 size = vec2(textureSize(u_scene, 0));
    vec2 pixel = v_uv * size;
    vec2 shift = vec2(0.0);
    float shine = 0.0;
    for (int i = 0; i < 4; i++) {
        vec4 wave = u_waves[i];
        vec2 away = pixel - vec2(wave.x, size.y - wave.y);
        float distance_out = length(away);
        float ring = max(0.0, 1.0 - abs(distance_out - wave.z) / RING_WIDTH);
        ring *= ring * wave.w;
        shift += away / max(distance_out, 1.0) * ring;
        shine += ring;
    }
    vec2 uv = (pixel - shift + u_shake) / size;
    vec3 color = texture(u_scene, uv).rgb + texture(u_glow, uv).rgb * u_glow_strength;
    f_color = vec4(color + shine * vec3(0.010, 0.013, 0.018), 1.0);
}
