"""pygame 그리기 도구: 색, 글꼴, 줄바꿈, 버튼, 게이지."""
from __future__ import annotations

import os
import sys
from typing import Callable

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


AVATAR_COLORS = {
    "professor": (74, 85, 162),
    "senior": (34, 170, 130),
    "rival": (235, 120, 60),
    "junior": (240, 170, 30),
    "me": Theme.ACCENT,
}

STAT_COLORS = {
    "research": (49, 130, 246),
    "mental": (140, 100, 235),
    "stamina": (3, 168, 124),
    "paper": (255, 148, 43),
}

# 한글이 나오는 글꼴을 운영체제별로 찾는다. assets/font.ttf를 두면 그것을 먼저 쓴다.
_FONT_FILES = [
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
    "C:/Windows/Fonts/malgun.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]
_FONT_NAMES = ["malgungothic", "applesdgothicneo", "nanumgothic", "notosanscjkkr",
               "notosanskr", "applegothic", "gulim"]


class Fonts:
    def __init__(self, base_dir: str) -> None:
        self.path = self._find(base_dir)
        self._cache: dict[tuple[int, bool], pygame.font.Font] = {}

    @staticmethod
    def _find(base_dir: str) -> str | None:
        for path in [os.path.join(base_dir, "assets", "font.ttf")] + _FONT_FILES:
            if os.path.isfile(path):
                return path
        for name in _FONT_NAMES:
            path = pygame.font.match_font(name)
            if path:
                return path
        return None   # 기본 글꼴로 대체된다(한글이 깨질 수 있음)

    def get(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        if key not in self._cache:
            font = pygame.font.Font(self.path, size)
            font.set_bold(bold)
            self._cache[key] = font
        return self._cache[key]


def wrap(font: pygame.font.Font, text: str, max_width: int) -> list[str]:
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


def draw_text(surface: pygame.Surface, font: pygame.font.Font, text: str, color, pos,
              max_width: int | None = None, line_gap: int = 6, align: str = "left") -> int:
    """글을 그리고 마지막 줄 아래의 y좌표를 돌려준다. pos는 align에 따라 왼쪽/가운데/오른쪽 기준점."""
    x, y = pos
    lines = wrap(font, text, max_width) if max_width else text.split("\n")
    for line in lines:
        image = font.render(line, True, color)
        if align == "center":
            surface.blit(image, (x - image.get_width() // 2, y))
        elif align == "right":
            surface.blit(image, (x - image.get_width(), y))
        else:
            surface.blit(image, (x, y))
        y += font.get_height() + line_gap
    return y - line_gap


def draw_card(surface: pygame.Surface, rect, color=Theme.CARD, radius: int = 18,
              border=None) -> None:
    pygame.draw.rect(surface, color, rect, border_radius=radius)
    if border:
        pygame.draw.rect(surface, border, rect, width=1, border_radius=radius)


def draw_gauge(surface: pygame.Surface, rect, ratio: float, color) -> None:
    rect = pygame.Rect(rect)
    radius = rect.height // 2
    pygame.draw.rect(surface, Theme.TRACK, rect, border_radius=radius)
    ratio = max(0.0, min(1.0, ratio))
    if ratio > 0:
        fill = pygame.Rect(rect.x, rect.y, max(rect.height, int(rect.width * ratio)), rect.height)
        pygame.draw.rect(surface, color, fill, border_radius=radius)


class Portraits:
    """인물 그림 보관소.

    assets/portraits/<인물 id>.png (또는 .jpg, .jpeg)가 있으면 원 모양으로 잘라 쓴다.
    파일이 없거나 열 수 없으면 None을 돌려주고, 그때는 색 원 아바타가 대신 그려진다.
    """

    EXTENSIONS = (".png", ".jpg", ".jpeg")
    SUPERSAMPLE = 3   # 크게 만든 뒤 줄여서 원 테두리를 부드럽게 한다

    def __init__(self, base_dir: str) -> None:
        self._dir = os.path.join(base_dir, "assets", "portraits")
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


_portraits: Portraits | None = None


def set_asset_dir(base_dir: str) -> None:
    """인물 그림을 찾을 기준 폴더를 정한다. 게임이 시작할 때 한 번 부른다."""
    global _portraits
    _portraits = Portraits(base_dir)


def draw_avatar(surface: pygame.Surface, fonts: Fonts, center, radius: int, char_id: str,
                name: str) -> None:
    """인물 그림이 있으면 그림을, 없으면 색 원에 이름 한 글자를 그린다."""
    portrait = _portraits.get(char_id, radius) if _portraits else None
    if portrait is not None:
        surface.blit(portrait, portrait.get_rect(center=center))
        return
    color = AVATAR_COLORS.get(char_id, Theme.FAINT)
    pygame.draw.circle(surface, color, center, radius)
    initial = name.split()[-1][0] if name else "?"
    font = fonts.get(max(12, int(radius * 0.95)), bold=True)
    image = font.render(initial, True, (255, 255, 255))
    surface.blit(image, image.get_rect(center=center))


def draw_chip(surface: pygame.Surface, font: pygame.font.Font, text: str, pos,
              fg=Theme.ACCENT, bg=Theme.ACCENT_SOFT) -> pygame.Rect:
    image = font.render(text, True, fg)
    rect = pygame.Rect(pos[0], pos[1], image.get_width() + 16, image.get_height() + 8)
    pygame.draw.rect(surface, bg, rect, border_radius=rect.height // 2)
    surface.blit(image, (rect.x + 8, rect.y + 4))
    return rect


class Button:
    """클릭할 수 있는 사각형. style: primary(강조), secondary(회색), card(제목+설명)."""

    def __init__(self, rect, label: str, on_click: Callable[[], None], *, style: str = "secondary",
                 sub: str = "", badge: str = "") -> None:
        self.rect = pygame.Rect(rect)
        self.label = label
        self.sub = sub
        self.badge = badge
        self.on_click = on_click
        self.style = style
        self.enabled = True

    def handle(self, event: pygame.event.Event) -> bool:
        if (self.enabled and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                and self.rect.collidepoint(event.pos)):
            self.on_click()
            return True
        return False

    def draw(self, surface: pygame.Surface, fonts: Fonts) -> None:
        hover = self.enabled and self.rect.collidepoint(pygame.mouse.get_pos())
        if self.style == "primary":
            if not self.enabled:
                bg, fg = Theme.TRACK, Theme.FAINT
            else:
                bg, fg = (Theme.ACCENT_HOVER if hover else Theme.ACCENT), (255, 255, 255)
            pygame.draw.rect(surface, bg, self.rect, border_radius=14)
            self._center(surface, fonts.get(18, bold=True), fg)
        elif self.style == "secondary":
            bg = Theme.LINE if hover else Theme.BG
            fg = Theme.TEXT if self.enabled else Theme.FAINT
            pygame.draw.rect(surface, bg, self.rect, border_radius=14)
            self._center(surface, fonts.get(16, bold=True), fg)
        else:
            self._draw_card(surface, fonts, hover)

    def _center(self, surface, font, color) -> None:
        image = font.render(self.label, True, color)
        surface.blit(image, image.get_rect(center=self.rect.center))

    def _draw_card(self, surface, fonts, hover) -> None:
        border = Theme.ACCENT if hover else Theme.LINE
        draw_card(surface, self.rect, Theme.ACCENT_SOFT if hover else Theme.CARD, 14, border)
        x = self.rect.x + 16
        if self.badge:
            badge_rect = pygame.Rect(x, self.rect.y + 14, 26, 26)
            pygame.draw.rect(surface, Theme.BG if not hover else Theme.CARD, badge_rect,
                             border_radius=8)
            image = fonts.get(14, bold=True).render(self.badge, True, Theme.SUB)
            surface.blit(image, image.get_rect(center=badge_rect.center))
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
