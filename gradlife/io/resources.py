"""게임이 읽고 쓰는 파일의 위치."""
from __future__ import annotations

import os
import sys


class ResourceLocator:
    """읽기 전용 자원(data/, assets/)과 저장 파일의 위치를 한곳에서 정한다.

    소스로 실행하면 둘 다 프로젝트 폴더를 쓴다. PyInstaller 실행 파일로 실행하면
    자원은 실행 파일이 풀리는 임시 폴더(sys._MEIPASS)에서 읽고, 저장 파일은
    실행 파일 옆에 둔다. 임시 폴더는 게임을 끄면 지워지기 때문이다.
    """

    SAVE_FILE = "save.json"

    def __init__(self, resource_dir: str, user_dir: str) -> None:
        self.resource_dir = resource_dir
        self.user_dir = user_dir

    @classmethod
    def detect(cls) -> "ResourceLocator":
        """지금 실행 방식(소스 / 실행 파일)에 맞는 위치를 고른다."""
        if getattr(sys, "frozen", False):
            return cls(getattr(sys, "_MEIPASS"), os.path.dirname(os.path.abspath(sys.executable)))
        package_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # gradlife/
        project_dir = os.path.dirname(package_dir)
        return cls(project_dir, project_dir)

    @property
    def data_dir(self) -> str:
        return os.path.join(self.resource_dir, "data")

    @property
    def save_path(self) -> str:
        return os.path.join(self.user_dir, self.SAVE_FILE)