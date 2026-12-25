"""Window with an OpenGL 3.3 core context at full Retina resolution.

pygame-ce cannot report a window's size in real pixels or turn on refresh sync for
its Window class, so those two calls go straight to the SDL library pygame loaded.
"""

import ctypes

import moderngl
import pygame


def _loaded_sdl() -> ctypes.CDLL:
    dyld = ctypes.CDLL(None)
    dyld._dyld_get_image_name.restype = ctypes.c_char_p
    for i in range(dyld._dyld_image_count()):
        path = dyld._dyld_get_image_name(i).decode()
        if path.rsplit("/", 1)[-1].startswith("libSDL2-"):
            return ctypes.CDLL(path)
    raise RuntimeError("pygame's SDL2 library is not loaded")


class GameWindow:
    def __init__(self, title: str, size: tuple[int, int], minimum: tuple[int, int]):
        for name, value in (
            (pygame.GL_CONTEXT_MAJOR_VERSION, 3),
            (pygame.GL_CONTEXT_MINOR_VERSION, 3),
            (pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE),
            (pygame.GL_CONTEXT_FLAGS, pygame.GL_CONTEXT_FORWARD_COMPATIBLE_FLAG),
        ):
            pygame.display.gl_set_attribute(name, value)
        self.window = pygame.Window(title, size, opengl=True, allow_high_dpi=True, resizable=True)
        self.window.minimum_size = minimum
        self.ctx = moderngl.create_context(require=330)
        self.fullscreen = False

        sdl = _loaded_sdl()
        int_p = ctypes.POINTER(ctypes.c_int)
        sdl.SDL_GetWindowFromID.restype = ctypes.c_void_p
        sdl.SDL_GetWindowFromID.argtypes = [ctypes.c_uint32]
        sdl.SDL_GL_GetDrawableSize.argtypes = [ctypes.c_void_p, int_p, int_p]
        sdl.SDL_GL_SetSwapInterval.argtypes = [ctypes.c_int]
        self._sdl = sdl
        self._handle = sdl.SDL_GetWindowFromID(self.window.id)
        self.synced = sdl.SDL_GL_SetSwapInterval(1) == 0

    def pixel_size(self) -> tuple[int, int]:
        w, h = ctypes.c_int(), ctypes.c_int()
        self._sdl.SDL_GL_GetDrawableSize(self._handle, w, h)
        return w.value, h.value

    def toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window.set_fullscreen(True)
        else:
            self.window.set_windowed()

    def flip(self) -> None:
        self.window.flip()
