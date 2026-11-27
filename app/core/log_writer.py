"""日志保存：只记录功能名与结果，不写入原始收发数据。"""
from __future__ import annotations

from datetime import datetime

LEVEL_TEXT = {"send": "发送", "ok": "成功", "fail": "失败", "info": "信息", "debug": "调试"}


class LogWriter:
    def __init__(self):
        self._fp = None
        self.path: str | None = None

    @property
    def active(self) -> bool:
        return self._fp is not None

    def start(self, path: str):
        self.stop()
        self._fp = open(path, "a", encoding="utf-8")
        self.path = path

    def stop(self):
        if self._fp:
            self._fp.close()
        self._fp, self.path = None, None

    def write(self, level: str, msg: str):
        if not self._fp:
            return
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._fp.write(f"[{ts}] [{LEVEL_TEXT.get(level, level)}] {msg}\n")
        self._fp.flush()
