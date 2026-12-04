"""pygame 그리기 도구: 색, 글꼴, 줄바꿈, 버튼, 게이지."""
from __future__ import annotations

import os
import sys
from typing import Callable, Sequence

import pygame

WIDTH, HEIGHT = 1000, 680


class Theme:
    BG = (242, 244, 246)
    CARD = (255, 255, 255)
    TEXT = (25, 31, 40)
    SUB = (107, 118, 132)
    FAINT = (176, 184, 193)
    LINE = (229, 232, 235)
    TRACK = (233, 236, 239)
    ACCENT = (49, 130, 246)
    ACCENT_HOVER = (27, 100, 218)
    ACCENT_SOFT = (232, 243, 255)
    HOVER = (247, 248, 250)
    PLUS = (3, 168, 124)
    MINUS = (240, 68, 82)
    WARN = (255, 148, 43)

STAT_COLORS = {
    "research": (49, 130, 246),
    "mental": (140, 100, 235),
    "stamina": (3, 168, 124),
    "paper": (255, 148, 43),
}

# 한글이 나오는 글꼴을 운영체제별로 찾는다. (보통 글꼴, 굵은 글꼴) 쌍이며,
# 굵은 글꼴 파일이 없으면 보통 글꼴을 가짜로 굵게 그린다.
# assets/font.ttf(와 assets/font-bold.ttf)를 두면 그것을 먼저 쓴다.
_FONT_FILES = [
    ("/System/Library/Fonts/AppleSDGothicNeo.ttc", None),
    ("/System/Library/Fonts/Supplemental/AppleGothic.ttf", None),
    ("C:/Windows/Fonts/malgun.ttf", "C:/Windows/Fonts/malgunbd.ttf"),
    ("/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
     "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
     "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
]
_FONT_NAMES = ["malgungothic", "applesdgothicneo", "nanumgothic", "notosanscjkkr",
               "notosanskr", "applegothic", "gulim"]


class ScaledFont:
    """논리 좌표로 크기를 재고, 화면 배율만큼 큰 글자를 그리는 글꼴.

    size()와 get_height()는 논리 좌표(WIDTH×HEIGHT 기준)로 돌려주고,
    render()는 실제 화면 크기의 이미지를 돌려준다. 이미지는 Canvas.blit()으로 붙인다.
    """

    def __init__(self, font: pygame.font.Font, scale: float) -> None:
        self._font = font
        self._scale = scale

    def render(self, text: str, antialias: bool, color) -> pygame.Surface:
        return self._font.render(text, antialias, color)

    def size(self, text: str) -> tuple[int, int]:
        width, height = self._font.size(text)
        return round(width / self._scale), round(height / self._scale)

    def get_height(self) -> int:
        return round(self._font.get_height() / self._scale)


class Fonts:
    def __init__(self, base_dir: str, scale: float = 1.0) -> None:
        self.scale = scale
        self.path, self.bold_path = self._find(base_dir)
        if self.path is None:
            print("한글 글꼴을 찾지 못해 기본 글꼴을 씁니다. 한글이 깨지면 assets/font.ttf를 넣어 주세요.",
                  file=sys.stderr)
        self._cache: dict[tuple[int, bool], ScaledFont] = {}

    @staticmethod
    def _find(base_dir: str) -> tuple[str | None, str | None]:
        """(보통 글꼴 경로, 굵은 글꼴 경로)를 돌려준다. 없으면 None."""
        assets = os.path.join(base_dir, "assets")
        candidates = [(os.path.join(assets, "font.ttf"), os.path.join(assets, "font-bold.ttf"))]
        for regular, bold in candidates + _FONT_FILES:
            if os.path.isfile(regular):
                return regular, bold if bold and os.path.isfile(bold) else None
        for name in _FONT_NAMES:
            path = pygame.font.match_font(name)
            if path:
                return path, None
        return None, None   # 기본 글꼴로 대체된다(한글이 깨질 수 있음)

    def get(self, size: int, bold: bool = False) -> ScaledFont:
        key = (size, bold)
        if key not in self._cache:
            use_bold_file = bold and self.bold_path is not None
            path = self.bold_path if use_bold_file else self.path
            font = pygame.font.Font(path, max(1, round(size * self.scale)))
            if bold and not use_bold_file:
                font.set_bold(True)   # 굵은 글꼴 파일이 없을 때만 가짜로 굵게 그린다
            self._cache[key] = ScaledFont(font, self.scale)
        return self._cache[key]


class Canvas:
    """논리 좌표(WIDTH×HEIGHT)로 그리면 화면 배율만큼 키워서 실제 화면에 그린다.

    도형은 실제 해상도에서 직접 그리고 글자는 큰 글꼴로 렌더링하므로,
    완성된 화면을 확대하는 방식과 달리 고해상도 화면에서도 선명하다.
    """

    def __init__(self, surface: pygame.Surface, scale: float) -> None:
        self.surface = surface
        self.scale = scale

    def px(self, value: float) -> int:
        """논리 길이를 실제 픽셀 길이로."""
        return round(value * self.scale)

    def to_logical(self, pos) -> tuple[int, int]:
        """실제 화면 좌표(마우스 위치 등)를 논리 좌표로."""
        return int(pos[0] / self.scale), int(pos[1] / self.scale)

    def logical_event(self, event: pygame.event.Event) -> pygame.event.Event:
        """마우스 이벤트라면 좌표를 논리 좌표로 바꾼 사본을, 아니면 그대로 돌려준다."""
        if not hasattr(event, "pos"):
            return event
        return pygame.event.Event(event.type, {**event.dict, "pos": self.to_logical(event.pos)})

    def _point(self, pos) -> tuple[int, int]:
        return self.px(pos[0]), self.px(pos[1])

    def _rect(self, rect) -> pygame.Rect:
        rect = pygame.Rect(rect)
        left, top = self.px(rect.left), self.px(rect.top)
        return pygame.Rect(left, top, self.px(rect.right) - left, self.px(rect.bottom) - top)

    def _width(self, width: int) -> int:
        return max(1, self.px(width)) if width else 0

    def fill(self, color) -> None:
        self.surface.fill(color)

    def line(self, color, start, end, width: int = 1) -> None:
        pygame.draw.line(self.surface, color, self._point(start), self._point(end),
                         max(1, self.px(width)))

    def circle(self, color, center, radius: float, width: int = 0) -> None:
        pygame.draw.circle(self.surface, color, self._point(center), self.px(radius),
                           self._width(width))

    def rect(self, color, rect, radius: int = 0, width: int = 0) -> None:
        pygame.draw.rect(self.surface, color, self._rect(rect), self._width(width),
                         border_radius=self.px(radius))

    def blit(self, image: pygame.Surface, pos, anchor: str = "topleft") -> None:
        """실제 크기 이미지를 논리 좌표 pos에 붙인다. anchor는 pos가 이미지의 어느 점인지."""
        target = image.get_rect()
        setattr(target, anchor, self._point(pos))
        self.surface.blit(image, target)


def wrap(font: ScaledFont, text: str, max_width: int) -> list[str]:
    """너비에 맞춰 줄을 나눈다. 띄어쓰기에서 끊고, 한 단어가 너무 길면 글자 단위로 끊는다."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        current = ""
        for word in paragraph.split(" "):
            candidate = word if not current else current + " " + word
            if font.size(candidate)[0] <= max_width:
                current = candidate
                continue
            if current:
                lines.append(current)
            current = ""
            for char in word:   # 단어 하나가 한 줄보다 긴 경우
                if font.size(current + char)[0] > max_width and current:
                    lines.append(current)
                    current = ""
                current += char
        lines.append(current)
    return lines


def draw_text(surface: Canvas, font: ScaledFont, text: str, color, pos,
              max_width: int | None = None, line_gap: int = 6, align: str = "left") -> int:
    """글을 그리고 마지막 줄 아래의 y좌표를 돌려준다. pos는 align에 따라 왼쪽/가운데/오른쪽 기준점."""
    x, y = pos
    lines = wrap(font, text, max_width) if max_width else text.split("\n")
    for line in lines:
        image = font.render(line, True, color)
        anchor = {"center": "midtop", "right": "topright"}.get(align, "topleft")
        surface.blit(image, (x, y), anchor)
        y += font.get_height() + line_gap
    return y - line_gap


def draw_card(surface: Canvas, rect, color=Theme.CARD, radius: int = 18,
              border=None) -> None:
    surface.rect(color, rect, radius)
    if border:
        surface.rect(border, rect, radius, width=1)

def draw_gauge(surface: Canvas, rect, ratio: float, color) -> None:
    rect = pygame.Rect(rect)
    radius = rect.height // 2
    surface.rect(Theme.TRACK, rect, radius)
    ratio = max(0.0, min(1.0, ratio))
    if ratio > 0:
        fill = pygame.Rect(rect.x, rect.y, max(rect.height, int(rect.width * ratio)), rect.height)
        surface.rect(color, fill, radius)


class Profiles:
    """인물 그림 보관소. 게임이 하나 만들어 화면들에 빌려준다.

    assets/profiles/<인물 id>.png (또는 .jpg, .jpeg)가 있으면 원 모양으로 잘라 쓰고,
    파일이 없거나 열 수 없으면 색 원에 이름 한 글자를 대신 그린다.
    """

    EXTENSIONS = (".png", ".jpg", ".jpeg")
    SUPERSAMPLE = 3   # 크게 만든 뒤 줄여서 원 테두리를 부드럽게 한다

    def __init__(self, base_dir: str) -> None:
        self._dir = os.path.join(base_dir, "assets", "profiles")
        self._originals: dict[str, pygame.Surface | None] = {}
        self._scaled: dict[tuple[str, int], pygame.Surface] = {}

    def _original(self, char_id: str) -> pygame.Surface | None:
        if char_id not in self._originals:
            self._originals[char_id] = self._load(char_id)
        return self._originals[char_id]

    def _load(self, char_id: str) -> pygame.Surface | None:
        # 인물 id가 파일 이름이 되므로 폴더 밖을 가리킬 수 있는 문자는 받지 않는다.
        if not char_id or not char_id.replace("_", "").isalnum():
            return None
        for extension in self.EXTENSIONS:
            path = os.path.join(self._dir, char_id + extension)
            if not os.path.isfile(path):
                continue
            try:
                image = pygame.image.load(path).convert_alpha()
            except (pygame.error, OSError) as error:
                print(f"인물 그림을 열 수 없어 기본 아바타를 씁니다: {path} ({error})",
                      file=sys.stderr)
                return None
            # 가운데를 기준으로 정사각형으로 자른다.
            side = min(image.get_size())
            if side == 0:
                return None
            crop = pygame.Rect(0, 0, side, side)
            crop.center = image.get_rect().center
            return image.subsurface(crop).copy()
        return None

    def get(self, char_id: str, radius: int) -> pygame.Surface | None:
        """지름 2*radius의 원 모양 그림. 그림이 없으면 None."""
        key = (char_id, radius)
        if key in self._scaled:
            return self._scaled[key]
        original = self._original(char_id)
        if original is None:
            return None
        big = radius * 2 * self.SUPERSAMPLE
        picture = pygame.transform.smoothscale(original, (big, big))
        mask = pygame.Surface((big, big), pygame.SRCALPHA)
        pygame.draw.circle(mask, (255, 255, 255, 255), (big // 2, big // 2), big // 2)
        picture.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)   # 원 밖을 투명하게
        result = pygame.transform.smoothscale(picture, (radius * 2, radius * 2))
        self._scaled[key] = result
        return result

    def draw(self, surface: Canvas, fonts: Fonts, center, radius: int, char_id: str,
             name: str, color) -> None:
        """인물 그림이 있으면 그림을, 없으면 color 원에 이름 한 글자를 그린다."""
        portrait = self.get(char_id, surface.px(radius))
        if portrait is not None:
            surface.blit(portrait, center, "center")
            return
        surface.circle(color, center, radius)
        initial = name.split()[-1][0] if name else "?"
        font = fonts.get(max(12, int(radius * 0.95)), bold=True)
        image = font.render(initial, True, (255, 255, 255))
        surface.blit(image, center, "center")
        
class SceneArt:
    """장면 그림 보관소. 게임이 하나 만들어 장면 화면에 빌려준다.

    assets/scenes/<씬 id>.png (또는 .jpg, .jpeg)가 있으면 무대 카드 자리에 꽉 채워 그린다.
    픽셀 아트가 뭉개지지 않도록 가장 가까운 픽셀로 확대하고, 비율이 다르면 가운데를 기준으로 자른다.
    파일이 없으면 draw()가 False를 돌려주고, 화면은 그림 없는 기존 모습으로 그린다.
    """

    EXTENSIONS = (".png", ".jpg", ".jpeg")

    def __init__(self, base_dir: str) -> None:
        self._dir = os.path.join(base_dir, "assets", "scenes")
        self._originals: dict[str, pygame.Surface | None] = {}
        self._scaled: dict[tuple[str, int, int, int], pygame.Surface] = {}

    def _original(self, scene_id: str) -> pygame.Surface | None:
        if scene_id not in self._originals:
            self._originals[scene_id] = self._load(scene_id)
        return self._originals[scene_id]

    def _load(self, scene_id: str) -> pygame.Surface | None:
        # 씬 id가 파일 이름이 되므로 폴더 밖을 가리킬 수 있는 문자는 받지 않는다.
        if not scene_id or not scene_id.replace("_", "").isalnum():
            return None
        for extension in self.EXTENSIONS:
            path = os.path.join(self._dir, scene_id + extension)
            if not os.path.isfile(path):
                continue
            try:
                return pygame.image.load(path).convert_alpha()
            except (pygame.error, OSError) as error:
                print(f"장면 그림을 열 수 없어 그림 없이 진행합니다: {path} ({error})",
                      file=sys.stderr)
                return None
        return None

    def get(self, scene_id: str, width: int, height: int, radius: int = 0) -> pygame.Surface | None:
        """width×height(실제 픽셀)를 꽉 채우는 그림. 모서리를 radius만큼 둥글게. 그림이 없으면 None."""
        key = (scene_id, width, height, radius)
        if key in self._scaled:
            return self._scaled[key]
        original = self._original(scene_id)
        if original is None or width <= 0 or height <= 0:
            return None
        src_w, src_h = original.get_size()
        factor = max(width / src_w, height / src_h)          # 덮어 채우기(cover)
        big = pygame.transform.scale(original, (max(width, round(src_w * factor)),
                                                max(height, round(src_h * factor))))
        crop = pygame.Rect(0, 0, width, height)
        crop.center = big.get_rect().center
        picture = big.subsurface(crop).copy()
        if radius:
            mask = pygame.Surface((width, height), pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
            picture.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)   # 모서리 밖을 투명하게
        self._scaled[key] = picture
        return picture

    def draw(self, surface: Canvas, rect, scene_id: str, radius: int = 18) -> bool:
        """rect(논리 좌표)에 장면 그림을 그린다. 그림이 없으면 아무것도 그리지 않고 False."""
        rect = pygame.Rect(rect)
        width = surface.px(rect.right) - surface.px(rect.left)
        height = surface.px(rect.bottom) - surface.px(rect.top)
        picture = self.get(scene_id, width, height, surface.px(radius))
        if picture is None:
            return False
        surface.blit(picture, rect.topleft)
        return True


def draw_shade(surface: Canvas, rect, alpha: int = 150, color=(22, 24, 32), radius: int = 18) -> None:
    """rect 위에 반투명 어둠을 덮는다. 그림 위에 글자나 버튼을 올릴 때 쓴다."""
    rect = pygame.Rect(rect)
    width = surface.px(rect.right) - surface.px(rect.left)
    height = surface.px(rect.bottom) - surface.px(rect.top)
    shade = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.rect(shade, (*color, alpha), shade.get_rect(), border_radius=surface.px(radius))
    surface.blit(shade, rect.topleft)


def draw_chip(surface: Canvas, font: ScaledFont, text: str, pos,
              fg=Theme.ACCENT, bg=Theme.ACCENT_SOFT) -> pygame.Rect:
    width, height = font.size(text)
    rect = pygame.Rect(pos[0], pos[1], width + 16, height + 8)
    surface.rect(bg, rect, rect.height // 2)
    surface.blit(font.render(text, True, fg), (rect.x + 8, rect.y + 4))
    return rect


class Button:
    """클릭하거나 단축키(hotkeys)를 누르면 on_click을 부르는 사각형.

    style: primary(강조), secondary(회색), card(제목+설명).
    """

    def __init__(self, rect, label: str, on_click: Callable[[], None], *, style: str = "secondary",
                 sub: str = "", badge: str = "", hotkeys: Sequence[int] = ()) -> None:
        self.rect = pygame.Rect(rect)
        self.label = label
        self.sub = sub
        self.badge = badge
        self.on_click = on_click
        self.style = style
        self.hotkeys = tuple(hotkeys)
        self.enabled = True

    def handle(self, event: pygame.event.Event) -> bool:
        if not self.enabled:
            return False
        clicked = (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                   and self.rect.collidepoint(event.pos))
        pressed = event.type == pygame.KEYDOWN and event.key in self.hotkeys
        if clicked or pressed:
            self.on_click()
            return True
        return False
    
    def draw(self, surface: Canvas, fonts: Fonts) -> None:
        hover = self.enabled and self.rect.collidepoint(surface.to_logical(pygame.mouse.get_pos()))
        if self.style == "primary":
            if not self.enabled:
                bg, fg = Theme.TRACK, Theme.FAINT
            else:
                bg, fg = (Theme.ACCENT_HOVER if hover else Theme.ACCENT), (255, 255, 255)
            surface.rect(bg, self.rect, 14)
            self._center(surface, fonts.get(18, bold=True), fg)
        elif self.style == "secondary":
            bg = Theme.LINE if hover else Theme.BG
            fg = Theme.TEXT if self.enabled else Theme.FAINT
            surface.rect(bg, self.rect, 14)
            self._center(surface, fonts.get(16, bold=True), fg)
        else:
            self._draw_card(surface, fonts, hover)

    def _center(self, surface, font, color) -> None:
        surface.blit(font.render(self.label, True, color), self.rect.center, "center")

    def _draw_card(self, surface, fonts, hover) -> None:
        border = Theme.ACCENT if hover else Theme.LINE
        draw_card(surface, self.rect, Theme.ACCENT_SOFT if hover else Theme.CARD, 14, border)
        x = self.rect.x + 16
        if self.badge:
            badge_rect = pygame.Rect(x, self.rect.y + 14, 26, 26)
            surface.rect(Theme.BG if not hover else Theme.CARD, badge_rect, 8)
            image = fonts.get(14, bold=True).render(self.badge, True, Theme.SUB)
            surface.blit(image, badge_rect.center, "center")
            x += 36
        width = self.rect.right - 14 - x
        title_font = fonts.get(18, bold=True)
        if not self.sub:
            lines = wrap(title_font, self.label, width)
            total = len(lines) * (title_font.get_height() + 4) - 4
            draw_text(surface, title_font, self.label, Theme.TEXT,
                      (x, self.rect.centery - total // 2), width, 4)
            return
        draw_text(surface, title_font, self.label, Theme.TEXT, (x, self.rect.y + 13), width, 4)
        draw_text(surface, fonts.get(13), self.sub, Theme.SUB, (x, self.rect.y + 42), width, 3)
