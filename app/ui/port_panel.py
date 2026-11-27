"""串口配置面板。"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QGroupBox, QFormLayout, QHBoxLayout,
                               QPushButton, QWidget, QVBoxLayout)

from app.core.serial_manager import (BAUDRATES, BYTESIZE_MAP, PARITY_MAP,
                                     STOPBITS_MAP, SerialConfig,
                                     list_serial_ports)


class PortPanel(QGroupBox):
    toggle_requested = Signal()  # 点击连接/断开按钮

    def __init__(self, parent=None):
        super().__init__("串口设置", parent)

        self.port_box = QComboBox()
        self.refresh_btn = QPushButton("刷新")
        self.baud_box = QComboBox()
        self.baud_box.setEditable(True)  # 允许自定义波特率
        self.baud_box.addItems([str(b) for b in BAUDRATES])
        self.baud_box.setCurrentText("115200")
        self.bytesize_box = QComboBox()
        self.bytesize_box.addItems(BYTESIZE_MAP.keys())
        self.bytesize_box.setCurrentText("8")
        self.parity_box = QComboBox()
        self.parity_box.addItems(PARITY_MAP.keys())
        self.stop_box = QComboBox()
        self.stop_box.addItems(STOPBITS_MAP.keys())
        self.flow_box = QComboBox()
        self.flow_box.addItems(["None", "RTS/CTS", "XON/XOFF"])
        self.connect_btn = QPushButton("打开串口")

        port_row = QWidget()
        h = QHBoxLayout(port_row)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.port_box, 1)
        h.addWidget(self.refresh_btn)

        form = QFormLayout()
        form.addRow("端口", port_row)
        form.addRow("波特率", self.baud_box)
        form.addRow("数据位", self.bytesize_box)
        form.addRow("校验位", self.parity_box)
        form.addRow("停止位", self.stop_box)
        form.addRow("流控", self.flow_box)

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.connect_btn)
        lay.addStretch(1)

        self.refresh_btn.clicked.connect(self.refresh_ports)
        self.connect_btn.clicked.connect(self.toggle_requested)
        self.refresh_ports()

    def refresh_ports(self):
        current = self.port_box.currentData()
        self.port_box.clear()
        for dev, desc in list_serial_ports():
            self.port_box.addItem(f"{dev} - {desc}", dev)
        idx = self.port_box.findData(current)
        if idx >= 0:
            self.port_box.setCurrentIndex(idx)

    def get_config(self) -> SerialConfig | None:
        port = self.port_box.currentData()
        if not port:
            return None
        try:
            baud = int(self.baud_box.currentText())
        except ValueError:
            return None
        return SerialConfig(
            port=port,
            baudrate=baud,
            bytesize=self.bytesize_box.currentText(),
            parity=self.parity_box.currentText(),
            stopbits=self.stop_box.currentText(),
            flow=self.flow_box.currentText(),
        )

    def set_connected(self, connected: bool):
        self.connect_btn.setText("关闭串口" if connected else "打开串口")
        for w in (self.port_box, self.refresh_btn, self.baud_box, self.bytesize_box,
                  self.parity_box, self.stop_box, self.flow_box):
            w.setEnabled(not connected)
