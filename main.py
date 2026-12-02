"""대학원 생존기 : 1학기를 버텨라

실행:  python main.py [--data 폴더] [--save 파일]
"""
import argparse
import sys

from gradlife.model.condition import DataError
from gradlife.game import Game
from gradlife.io.resources import ResourceLocator


def show_error(message: str) -> None:
    """오류를 알린다. 콘솔 없는 실행 파일에서는 메시지 창으로 보여 준다."""
    print(message, file=sys.stderr)
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "대학원 생존기", 0x10)


def main() -> int:
    locator = ResourceLocator.detect()
    parser = argparse.ArgumentParser(description="대학원 생존기")
    parser.add_argument("--data", default=locator.data_dir, help="데이터 폴더")
    parser.add_argument("--save", default=locator.save_path, help="저장 파일")
    args = parser.parse_args()

    try:
        game = Game(locator.resource_dir, args.data, args.save)
    except DataError as error:
        show_error(f"데이터 오류: {error}")
        return 1
    game.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())