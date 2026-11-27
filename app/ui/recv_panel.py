"""日志面板：只显示发射的功能与回复结果（成功=绿色，失败=红色），不暴露原始收发数据。"""
from datetime import datetime
from html import escape

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QGroupBox, QHBoxLayout,
                               QInputDialog, QLineEdit, QMessageBox,
                               QPushButton, QTextEdit, QVBoxLayout)

from app.core.log_writer import LogWriter
from app.utils import bytes_to_hex

MAX_BLOCKS = 5000
DEBUG_PASSWORD = "SHJC"  # 调试日志默认密码
COLORS = {"ok": "#1e9e4a", "fail": "#d93025", "info": "#555555",
          "send": "#1a5fb4", "debug": "#8e44ad"}


class RecvPanel(QGroupBox):
    def __init__(self, log_writer: LogWriter, parent=None):
        super().__init__("日志", parent)
        self.log_writer = log_writer

        self.view = QTextEdit()
        self.view.setReadOnly(True)
        self.view.document().setMaximumBlockCount(MAX_BLOCKS)
        self.view.setFont(QFont("Menlo, Consolas, monospace", 12))

        self.scroll_chk = QCheckBox("自动滚动")
        self.scroll_chk.setChecked(True)
        self.log_chk = QCheckBox("保存日志")
        self.debug_chk = QCheckBox("调试完整日志")
        self.debug_chk.setToolTip("显示原始收发数据，开启需要密码")
        self.clear_btn = QPushButton("清空")

        bar = QHBoxLayout()
        bar.addWidget(self.scroll_chk)
        bar.addWidget(self.log_chk)
        bar.addWidget(self.debug_chk)
        bar.addStretch(1)
        bar.addWidget(self.clear_btn)

        lay = QVBoxLayout(self)
        lay.addLayout(bar)
        lay.addWidget(self.view)

        self.clear_btn.clicked.connect(self.view.clear)
        self.log_chk.toggled.connect(self._on_log_toggled)
        self.debug_chk.clicked.connect(self._on_debug_clicked)

    @property
    def debug_enabled(self) -> bool:
        return self.debug_chk.isChecked()

    def _on_debug_clicked(self, checked: bool):
        if not checked:
            self.log("info", "调试日志已关闭")
            return
        pwd, ok = QInputDialog.getText(self, "开启调试", "请输入调试密码：",
                                       QLineEdit.Password)
        if ok and pwd == DEBUG_PASSWORD:
            self.log("info", "调试日志已开启（将显示原始数据）")
        else:
            self.debug_chk.setChecked(False)
            if ok:
                QMessageBox.warning(self, "密码错误", "调试密码不正确")

    def log_debug(self, text: str):
        """仅在调试开关打开时输出。"""
        if self.debug_enabled:
            self.log("debug", text)

    def log_raw(self, direction: str, data: bytes):
        if self.debug_enabled:
            self.log("debug", f"{direction} {bytes_to_hex(data).strip()}")

    def log(self, level: str, msg: str):
        """level: send(发射) / ok(成功,绿) / fail(失败,红) / info(提示)"""
        ts = datetime.now().strftime("%H:%M:%S")
        self.view.append(
            f'<span style="color:#888">[{ts}]</span> '
            f'<span style="color:{COLORS.get(level, COLORS["info"])}">{escape(msg)}</span>')
        if self.scroll_chk.isChecked():
            bar = self.view.verticalScrollBar()
            bar.setValue(bar.maximum())
        self.log_writer.write(level, msg)

    def append_info(self, msg: str):
        self.log("info", msg)

    def _on_log_toggled(self, on: bool):
        if on:
            path, _ = QFileDialog.getSaveFileName(
                self, "选择日志文件",
                datetime.now().strftime("serial_%Y%m%d_%H%M%S.log"),
                "Log (*.log *.txt)")
            if not path:
                self.log_chk.setChecked(False)
                return
            self.log_writer.start(path)
            self.append_info(f"日志保存到 {path}")
        else:
            self.log_writer.stop()
