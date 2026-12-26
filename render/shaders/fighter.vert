#version 330 core
// Places one frame of a sprite sheet, measured in pixels from the top left of the target.
uniform vec4 u_rect;    // left, top, width, height
uniform vec4 u_source;  // the frame inside the sheet, also in pixels
uniform vec2 u_target;
uniform bool u_flip;
uniform sampler2D u_image;
out vec2 v_uv;

void main() {
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    vec2 pixel = u_rect.xy + corner * u_rect.zw;
    vec2 inside = vec2(u_flip ? 1.0 - corner.x : corner.x, corner.y);
    v_uv = (u_source.xy + inside * u_source.zw) / vec2(textureSize(u_image, 0));
    vec2 clip = pixel / u_target * 2.0 - 1.0;
    gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0);
}
