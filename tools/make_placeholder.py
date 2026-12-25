"""Draw the placeholder fighter: an original character, 56 pixels tall on a 96 x 96 canvas.

Run with: uv run python -m tools.make_placeholder
"""

from pathlib import Path

import pygame

OUTPUT = Path(__file__).resolve().parent.parent / "render" / "sprites" / "placeholder.png"
OUTLINE = (24, 18, 38)
SKIN, SKIN_DARK = (232, 176, 132), (190, 128, 96)
HAIR, HAIR_LIGHT = (52, 74, 92), (86, 120, 138)
COAT, COAT_DARK, COAT_LIGHT = (44, 140, 124), (28, 96, 92), (84, 184, 156)
PANTS, PANTS_DARK = (74, 66, 104), (54, 46, 80)
WRAP, WRAP_DARK = (222, 206, 172), (176, 156, 126)
BELT, BOOT = (206, 122, 52), (92, 58, 50)

# Drawn back to front: colour, then left, top, width, height. The fighter faces right.
BLOCKS = [
    # back arm, raised in a guard
    (COAT_DARK, (35, 53, 7, 10)), (COAT_DARK, (33, 59, 7, 7)), (WRAP_DARK, (33, 53, 6, 7)),
    # back leg and boot
    (PANTS_DARK, (38, 70, 9, 10)), (PANTS_DARK, (35, 77, 8, 9)), (BOOT, (33, 85, 11, 6)),
    # front leg and boot
    (PANTS, (48, 70, 10, 10)), (PANTS, (52, 77, 8, 9)), (BOOT, (52, 85, 12, 6)),
    # body
    (COAT, (39, 52, 19, 17)), (COAT_DARK, (39, 52, 5, 17)), (COAT_LIGHT, (53, 53, 3, 13)),
    (BELT, (39, 67, 19, 4)), (BELT, (36, 69, 4, 8)),
    # head
    (SKIN_DARK, (46, 49, 7, 4)), (SKIN, (42, 39, 16, 11)), (SKIN_DARK, (42, 48, 14, 2)),
    (OUTLINE, (53, 43, 2, 3)),
    (HAIR, (39, 37, 18, 5)), (HAIR, (39, 40, 5, 8)), (HAIR, (36, 38, 4, 5)),
    (HAIR_LIGHT, (44, 37, 9, 2)),
    # front arm and wrapped fist
    (COAT, (52, 54, 8, 8)), (COAT_LIGHT, (57, 57, 8, 6)), (WRAP, (63, 51, 8, 8)),
    (WRAP_DARK, (63, 57, 8, 2)),
]  # fmt: skip


def draw() -> pygame.Surface:
    art = pygame.Surface((96, 96), pygame.SRCALPHA)
    for color, rect in BLOCKS:
        art.fill(color, rect)
    result = pygame.Surface(art.get_size(), pygame.SRCALPHA)
    shape = pygame.mask.from_surface(art).to_surface(setcolor=OUTLINE, unsetcolor=(0, 0, 0, 0))
    for offset in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        result.blit(shape, offset)
    result.blit(art, (0, 0))
    return result


if __name__ == "__main__":
    sprite = draw()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(sprite, OUTPUT)
    print(OUTPUT, sprite.get_bounding_rect())
