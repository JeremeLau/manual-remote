"""打包脚本: python build.py
需在目标平台上运行（Windows 上打 .exe，macOS 上打 .app，Linux 上打可执行文件）。
产物位于 dist/ 目录。
"""
import sys

import PyInstaller.__main__

NAME = "Manual Remote"

args = [
    "main.py",
    "--name", NAME,
    "--windowed",   # 不显示控制台
    "--noconfirm",
    "--clean",
    # "--icon", "assets/icon.ico",   # Windows 用 .ico，macOS 用 .icns
]
# Windows/Linux 打成单文件；macOS 的 .app 用目录模式更稳
if sys.platform != "darwin":
    args.append("--onefile")

PyInstaller.__main__.run(args)
