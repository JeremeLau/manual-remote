"""主窗口：组装各面板，连接 SerialManager 信号。"""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QTabWidget, QVBoxLayout, QWidget)

from app.core.log_writer import LogWriter
from app.core.protocol import FrameParser, describe_frame, summarize_frame
from app.core.serial_manager import SerialManager
from app.ui.port_panel import PortPanel
from app.ui.recv_panel import RecvPanel
from app.ui.rf_panel import RfPanel
from app.ui.send_panel import SendPanel

REPLY_TIMEOUT_MS = 2000  # 发射后等待模组回复的超时时间


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Manual Remote V0.2")
        self.resize(980, 640)

        self.serial = SerialManager(self)
        self.log_writer = LogWriter()
        self.rx_count = 0
        self.tx_count = 0

        self.port_panel = PortPanel()
        self.port_panel.setFixedWidth(260)
        self.recv_panel = RecvPanel(self.log_writer)
        self.send_panel = SendPanel()
        self.rf_panel = RfPanel()
        self.parser = FrameParser()
        self._awaiting_reply = False
        self._reply_timer = QTimer(self)
        self._reply_timer.setSingleShot(True)
        self._reply_timer.timeout.connect(self._on_reply_timeout)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.rf_panel, "433 功能")
        self.tabs.addTab(self.send_panel, "手动发送")
        self.tabs.setEnabled(False)

        right = QVBoxLayout()
        right.addWidget(self.recv_panel, 1)
        right.addWidget(self.tabs)
        root = QHBoxLayout()
        root.addWidget(self.port_panel)
        root.addLayout(right, 1)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

        self.status_label = QLabel("未连接")
        self.count_label = QLabel()
        self.statusBar().addWidget(self.status_label, 1)
        self.statusBar().addPermanentWidget(self.count_label)
        self._update_counts()

        # 信号连接
        self.port_panel.toggle_requested.connect(self._toggle_connection)
        self.send_panel.send_requested.connect(self._on_manual_send)
        self.send_panel.message.connect(self._show_error)
        self.rf_panel.send_requested.connect(self._send_rf)
        self.rf_panel.message.connect(self._show_error)
        self.serial.opened.connect(self._on_opened)
        self.serial.closed.connect(self._on_closed)
        self.serial.data_received.connect(self._on_rx)
        self.serial.data_sent.connect(self._on_tx)
        self.serial.error.connect(self._show_error)

    # ---- 槽函数 ----
    def _toggle_connection(self):
        if self.serial.is_open:
            self.serial.close()
            return
        cfg = self.port_panel.get_config()
        if cfg is None:
            self._show_error("请选择有效的端口与波特率")
            return
        self.serial.open(cfg)
        self._cfg = cfg

    def _on_opened(self):
        self.port_panel.set_connected(True)
        self.tabs.setEnabled(True)
        self.parser.reset()
        c = self._cfg
        self.status_label.setText(
            f"已连接 {c.port} @ {c.baudrate} {c.bytesize}{c.parity[0]}{c.stopbits}")

    def _on_closed(self):
        self.port_panel.set_connected(False)
        self.send_panel.stop_loop()
        self._reply_timer.stop()
        self._awaiting_reply = False
        self.tabs.setEnabled(False)
        self.status_label.setText("未连接")

    def _send_rf(self, frame: bytes, label: str):
        if self.serial.write(frame):
            self.recv_panel.log("send", f"发射：{label}")
            self._reply_timer.start(REPLY_TIMEOUT_MS)
            self._awaiting_reply = True

    def _on_manual_send(self, data: bytes):
        if self.serial.write(data):
            self.recv_panel.log("send", f"手动发送 {len(data)} 字节")

    def _on_reply_timeout(self):
        if self._awaiting_reply:
            self._awaiting_reply = False
            self.recv_panel.log("fail", "回复：超时无响应")

    def _on_rx(self, data: bytes):
        self.rx_count += len(data)
        self._update_counts()
        self.recv_panel.log_raw("RX", data)
        for f in self.parser.feed(data):
            if self.recv_panel.debug_enabled:
                self.recv_panel.log_debug(describe_frame(f))
            level, text = summarize_frame(f)
            if level in ("ok", "fail"):
                self._awaiting_reply = False
                self._reply_timer.stop()
            self.recv_panel.log(level, text)

    def _on_tx(self, data: bytes):
        self.tx_count += len(data)
        self._update_counts()
        self.recv_panel.log_raw("TX", data)

    def _update_counts(self):
        self.count_label.setText(f"RX: {self.rx_count}  TX: {self.tx_count}")

    def _show_error(self, msg: str):
        # 定时发送期间的错误只写状态栏，避免弹窗刷屏
        self.statusBar().showMessage(msg, 5000)
        self.recv_panel.append_info(msg)

    def closeEvent(self, event):
        self.send_panel.stop_loop()
        self.serial.close()
        self.log_writer.stop()
        super().closeEvent(event)
