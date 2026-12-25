"""Text drawn at screen resolution, on top of the enlarged picture."""

import moderngl
import pygame

REFRESH_FRAMES = 15


class TimingText:
    def __init__(self, ctx: moderngl.Context):
        self.ctx = ctx
        self.times: list[float] = []
        self.label = "Frame work: measuring"
        self.texture: moderngl.Texture | None = None
        self._drawn: tuple[str, int] | None = None
        self._fonts: dict[int, pygame.Font] = {}

    def record(self, ms: float) -> None:
        self.times.append(ms)
        if len(self.times) >= REFRESH_FRAMES:
            average = sum(self.times) / len(self.times)
            self.label = f"Frame work: {average:.1f} ms   worst {max(self.times):.1f} ms"
            self.times.clear()

    def prepare(self, scale: int, extra: str) -> moderngl.Texture:
        """Return the text as a texture, redrawing it only when it changes."""
        wanted = (self.label + extra, scale)
        if wanted != self._drawn:
            if scale not in self._fonts:
                self._fonts[scale] = pygame.Font(None, 11 * scale)
            image = self._fonts[scale].render(wanted[0], True, (255, 255, 255))
            data = pygame.image.tobytes(image, "RGBA")
            if self.texture is None or self.texture.size != image.get_size():
                if self.texture is not None:
                    self.texture.release()
                self.texture = self.ctx.texture(image.get_size(), 4, data)
                self.texture.filter = (moderngl.NEAREST, moderngl.NEAREST)
            else:
                self.texture.write(data)
            self._drawn = wanted
        return self.texture
