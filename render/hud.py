"""Text drawn at screen resolution, on top of the enlarged picture."""

import moderngl
import pygame

REFRESH_FRAMES = 15


class TextCache:
    """Turns text into textures, keeping the ones used recently."""

    def __init__(self, ctx: moderngl.Context, limit: int = 64):
        self.ctx = ctx
        self.limit = limit
        self._fonts: dict[int, pygame.Font] = {}
        self._textures: dict[tuple[str, int], moderngl.Texture] = {}

    def get(self, text: str, pixels: int) -> moderngl.Texture:
        key = (text, pixels)
        if key not in self._textures:
            if len(self._textures) >= self.limit:
                self._textures.pop(next(iter(self._textures))).release()
            if pixels not in self._fonts:
                self._fonts[pixels] = pygame.Font(None, pixels)
            image = self._outlined(self._fonts[pixels], text, max(pixels // 16, 1))
            texture = self.ctx.texture(image.get_size(), 4, pygame.image.tobytes(image, "RGBA"))
            texture.filter = (moderngl.NEAREST, moderngl.NEAREST)
            self._textures[key] = texture
        return self._textures[key]

    @staticmethod
    def _outlined(font: pygame.Font, text: str, edge: int) -> pygame.Surface:
        """White letters with a dark edge, so they can be read over anything."""
        letters = font.render(text, True, (255, 255, 255))
        dark = font.render(text, True, (16, 10, 24))
        size = (letters.width + 2 * edge, letters.height + 2 * edge)
        image = pygame.Surface(size, pygame.SRCALPHA)
        for x in (0, edge, 2 * edge):
            for y in (0, edge, 2 * edge):
                image.blit(dark, (x, y))
        image.blit(letters, (edge, edge))
        return image


class FrameTimes:
    """The frame time line shown on screen, updated a few times a second."""

    def __init__(self):
        self.times: list[float] = []
        self.label = "Frame work: measuring"

    def record(self, ms: float) -> None:
        self.times.append(ms)
        if len(self.times) >= REFRESH_FRAMES:
            average = sum(self.times) / len(self.times)
            self.label = f"Frame work: {average:.1f} ms   worst {max(self.times):.1f} ms"
            self.times.clear()
