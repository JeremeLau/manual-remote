"""发送面板：文本/HEX、行尾追加、定时循环发送。"""
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGroupBox, QHBoxLayout,
                               QPlainTextEdit, QPushButton, QSpinBox,
                               QVBoxLayout, QLabel)

from app.utils import hex_to_bytes

LINE_ENDINGS = {"无": b"", "\\n (LF)": b"\n", "\\r (CR)": b"\r", "\\r\\n (CRLF)": b"\r\n"}


class SendPanel(QGroupBox):
    send_requested = Signal(bytes)
    message = Signal(str)  # 用于向主窗口报告输入错误

    def __init__(self, parent=None):
        super().__init__("发送区", parent)

        self.edit = QPlainTextEdit()
        self.edit.setFixedHeight(80)
        self.edit.setPlaceholderText("输入要发送的内容")

        self.hex_chk = QCheckBox("HEX发送")
        self.eol_box = QComboBox()
        self.eol_box.addItems(LINE_ENDINGS.keys())
        self.loop_chk = QCheckBox("定时发送")
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(10, 3_600_000)
        self.interval_spin.setValue(1000)
        self.interval_spin.setSuffix(" ms")
        self.send_btn = QPushButton("发送")

        bar = QHBoxLayout()
        bar.addWidget(self.hex_chk)
        bar.addWidget(QLabel("行尾"))
        bar.addWidget(self.eol_box)
        bar.addWidget(self.loop_chk)
        bar.addWidget(self.interval_spin)
        bar.addStretch(1)
        bar.addWidget(self.send_btn)

        lay = QVBoxLayout(self)
        lay.addWidget(self.edit)
        lay.addLayout(bar)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.send_now)
        self.send_btn.clicked.connect(self.send_now)
        self.loop_chk.toggled.connect(self._on_loop_toggled)
        self.interval_spin.valueChanged.connect(
            lambda v: self._timer.isActive() and self._timer.setInterval(v))

    def build_payload(self) -> bytes | None:
        text = self.edit.toPlainText()
        try:
            if self.hex_chk.isChecked():
                data = hex_to_bytes(text)
            else:
                data = text.encode("utf-8")
        except ValueError as e:
            self.message.emit(f"发送内容无效: {e}")
            return None
        data += LINE_ENDINGS[self.eol_box.currentText()]
        return data or None

    def send_now(self):
        data = self.build_payload()
        if data:
            self.send_requested.emit(data)

    def _on_loop_toggled(self, on: bool):
        if on:
            self._timer.start(self.interval_spin.value())
        else:
            self._timer.stop()

    def stop_loop(self):
        self.loop_chk.setChecked(False)
