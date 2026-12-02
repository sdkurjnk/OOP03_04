"""화면 배율(DPI) 처리.

Windows는 DPI를 모르는 프로그램의 창을 비트맵으로 늘려서 보여 주기 때문에 글자가 흐려진다.
그래서 시작할 때 DPI 인식을 켜고, 운영체제 배율만큼 크게 그린다.
"""
from __future__ import annotations

import os
import sys

import pygame

SCALE_ENV = "GRADLIFE_SCALE"   # 배율을 직접 정하고 싶을 때 쓰는 환경 변수 (예: 1.5)


def enable_dpi_awareness() -> None:
    """Windows가 창을 비트맵으로 늘리지 않게 한다. pygame.init()보다 먼저 불러야 한다."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)   # 시스템 DPI 인식 (Windows 8.1 이상)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()    # 예전 Windows
        except (AttributeError, OSError):
            pass


def detect_scale(width: int, height: int) -> float:
    """논리 크기 width×height 창을 몇 배로 그릴지 정한다. pygame.init() 뒤에 부른다.

    운영체제 배율을 따르되, 창이 화면보다 커지지 않게 줄인다. 1보다 작게는 하지 않는다.
    """
    override = os.environ.get(SCALE_ENV)
    if override:
        try:
            return max(0.5, float(override))
        except ValueError:
            pass

    scale = _system_scale()
    try:
        desktop_width, desktop_height = pygame.display.get_desktop_sizes()[0]
        scale = min(scale, desktop_width * 0.95 / width, desktop_height * 0.9 / height)
    except (pygame.error, IndexError):
        pass
    return max(1.0, scale)


def _system_scale() -> float:
    if sys.platform != "win32":
        return 1.0
    import ctypes
    try:
        return ctypes.windll.user32.GetDpiForSystem() / 96   # 96 DPI가 100%
    except (AttributeError, OSError):
        return 1.0