"""
向后兼容：无子命令时等价于 `python cli.py run …`。

用法见 cli.py。
"""

import sys


def _entry() -> None:
    if len(sys.argv) >= 2 and sys.argv[1] in ("run", "serve", "-h", "--help"):
        pass
    else:
        sys.argv.insert(1, "run")
    from cli import main as cli_main

    cli_main()


if __name__ == "__main__":
    _entry()
