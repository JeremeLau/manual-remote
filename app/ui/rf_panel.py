"""433M 功能面板：选择通道/设备ID，点击功能按钮自动组包发送。"""
from functools import partial

from PySide6.QtCore import QRegularExpression, Signal
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPushButton,
                               QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from app.core.protocol import F1_TYPES, build_frame, build_rf_payload
from app.core.rf_commands import GROUPS, SENSOR_TYPES, RfCommand, RfGroup

COLS = 4


class RfPanel(QWidget):
    send_requested = Signal(bytes, str)  # (串口帧, 描述)
    message = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        # ---- 公共参数 ----
        self.id_edit = QLineEdit("000001")
        self.id_edit.setMaximumWidth(90)
        self.id_edit.setValidator(QRegularExpressionValidator(
            QRegularExpression("[0-9A-Fa-f]{0,6}")))
        self.id_edit.setToolTip("设备编号 A3 A2 A1，6 位 HEX")
        self.f1_box = QComboBox()
        for k, v in F1_TYPES.items():
            self.f1_box.addItem(f"0x{k:02X} {v}", k)
        self.ver_spin = QSpinBox()
        self.ver_spin.setRange(0, 255)
        self.head_chk = QCheckBox("校验含帧头")
        self.head_chk.setChecked(True)
        self.head_chk.setToolTip("串口帧 E1 累加和是否包含帧头 90 EB（文档未明确，可切换验证）")

        top = QHBoxLayout()
        for text, w in (("设备ID", self.id_edit), ("透传类型 F1", self.f1_box),
                        ("版本 V1", self.ver_spin)):
            top.addWidget(QLabel(text))
            top.addWidget(w)
        top.addWidget(self.head_chk)
        top.addStretch(1)

        # ---- 通道 ----
        self.ch_checks: list[QCheckBox] = []
        ch_grid = QGridLayout()
        for i in range(16):
            cb = QCheckBox(str(i + 1))
            self.ch_checks.append(cb)
            ch_grid.addWidget(cb, i // 8, i % 8)
        self.ch_checks[0].setChecked(True)
        all_btn, none_btn = QPushButton("全选"), QPushButton("清除")
        all_btn.clicked.connect(lambda: self._set_all(True))
        none_btn.clicked.connect(lambda: self._set_all(False))
        ch_row = QHBoxLayout()
        ch_row.addWidget(QLabel("通道"))
        ch_row.addLayout(ch_grid)
        ch_row.addWidget(all_btn)
        ch_row.addWidget(none_btn)
        ch_row.addStretch(1)

        # ---- 参数控件（各页共用）----
        self.percent_spin = QSpinBox()
        self.percent_spin.setRange(0, 100)
        self.percent_spin.setSuffix(" %")
        self.angle_spin = QSpinBox()
        self.angle_spin.setRange(0, 255)
        self.sensor_box = QComboBox()
        for k, v in SENSOR_TYPES.items():
            self.sensor_box.addItem(v, k)

        # ---- 功能页 ----
        self.pages = QTabWidget()
        for g in GROUPS:
            self.pages.addTab(self._build_page(g), g.title)

        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addLayout(ch_row)
        lay.addWidget(self.pages)

    # ---- 构建 ----
    def _build_page(self, group: RfGroup) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        params = {c.param for c in group.commands if c.param}
        if params:
            row = QHBoxLayout()
            if "percent" in params:
                row.addWidget(QLabel("百分比 D1"))
                row.addWidget(self.percent_spin)
            if "angle" in params:
                row.addWidget(QLabel("角度系数 D1 (0~255，0=立即停止)"))
                row.addWidget(self.angle_spin)
            if "sensor" in params:
                row.addWidget(QLabel("传感器类型 D2"))
                row.addWidget(self.sensor_box)
            row.addStretch(1)
            v.addLayout(row)
        if group.single_channel:
            tip = QLabel("提示：设置模式每次仅允许设置单个通道")
            tip.setStyleSheet("color:#c0392b")
            v.addWidget(tip)
        grid = QGridLayout()
        for idx, cmd in enumerate(group.commands):
            btn = QPushButton(cmd.name)
            btn.setMinimumHeight(30)
            btn.clicked.connect(partial(self._on_command, group, cmd))
            grid.addWidget(btn, idx // COLS, idx % COLS)
        v.addLayout(grid)
        v.addStretch(1)
        return page

    def _set_all(self, on: bool):
        for cb in self.ch_checks:
            cb.setChecked(on)

    def channel_mask(self) -> int:
        return sum(1 << i for i, cb in enumerate(self.ch_checks) if cb.isChecked())

    # ---- 点击处理 ----
    def _on_command(self, group: RfGroup, cmd: RfCommand):
        text = self.id_edit.text()
        if len(text) != 6:
            self.message.emit("设备ID 需为 6 位 HEX（如 000001）")
            return
        mask = self.channel_mask()
        if mask == 0:
            self.message.emit("请至少选择一个通道")
            return
        if group.single_channel and bin(mask).count("1") != 1:
            self.message.emit("设置模式每次仅允许选择单个通道")
            return
        if cmd.danger and QMessageBox.question(
                self, "确认", f"确定要执行「{cmd.name}」吗？") != QMessageBox.Yes:
            return

        d1, d2 = cmd.d1, cmd.d2
        if cmd.param == "percent":
            d1 = self.percent_spin.value()
        elif cmd.param == "angle":
            d1 = self.angle_spin.value()
        elif cmd.param == "sensor":
            d2 = self.sensor_box.currentData()

        payload = build_rf_payload(int(text, 16), mask, cmd.c1, d1, d2)
        frame = build_frame(self.f1_box.currentData(), payload,
                            version=self.ver_spin.value(),
                            include_head=self.head_chk.isChecked())
        self.send_requested.emit(frame, f"{group.title}/{cmd.name}")
