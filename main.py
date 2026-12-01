"""대학원 생존기 : 1학기를 버텨라

실행:  python main.py [--data 폴더] [--save 파일]
"""
import argparse
import os
import sys

from gradlife.condition import DataError
from gradlife.game import Game


def main() -> int:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="대학원 생존기")
    parser.add_argument("--data", default=os.path.join(base_dir, "data"), help="데이터 폴더")
    parser.add_argument("--save", default=os.path.join(base_dir, "save.json"), help="저장 파일")
    args = parser.parse_args()

    try:
        game = Game(base_dir, args.data, args.save)
    except DataError as error:
        print(f"데이터 오류: {error}", file=sys.stderr)
        return 1
    game.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
