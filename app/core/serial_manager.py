"""串口核心：配置、后台读取线程、管理器。与 UI 解耦，仅通过 Qt 信号通信。"""
from __future__ import annotations

import threading
from dataclasses import dataclass

import serial
from serial.tools import list_ports
from PySide6.QtCore import QObject, QThread, Signal

PARITY_MAP = {
    "None": serial.PARITY_NONE,
    "Even": serial.PARITY_EVEN,
    "Odd": serial.PARITY_ODD,
    "Mark": serial.PARITY_MARK,
    "Space": serial.PARITY_SPACE,
}
STOPBITS_MAP = {
    "1": serial.STOPBITS_ONE,
    "1.5": serial.STOPBITS_ONE_POINT_FIVE,
    "2": serial.STOPBITS_TWO,
}
BYTESIZE_MAP = {
    "5": serial.FIVEBITS,
    "6": serial.SIXBITS,
    "7": serial.SEVENBITS,
    "8": serial.EIGHTBITS,
}
BAUDRATES = [1200, 2400, 4800, 9600, 19200, 38400, 57600,
             115200, 230400, 460800, 921600]


@dataclass
class SerialConfig:
    port: str
    baudrate: int = 115200
    bytesize: str = "8"
    parity: str = "None"
    stopbits: str = "1"
    flow: str = "None"  # None / RTS/CTS / XON/XOFF


def list_serial_ports() -> list[tuple[str, str]]:
    """返回 [(设备名, 描述)]。"""
    return [(p.device, p.description) for p in sorted(list_ports.comports())]


class _ReaderThread(QThread):
    data_received = Signal(bytes)
    error = Signal(str)

    def __init__(self, ser: serial.Serial):
        super().__init__()
        self._ser = ser
        self._running = True

    def run(self):
        while self._running:
            try:
                data = self._ser.read(self._ser.in_waiting or 1)
                if data:
                    self.data_received.emit(data)
            except (serial.SerialException, OSError) as e:
                if self._running:
                    self.error.emit(str(e))
                break

    def stop(self):
        self._running = False
        self.wait(1000)


class SerialManager(QObject):
    opened = Signal()
    closed = Signal()
    data_received = Signal(bytes)
    data_sent = Signal(bytes)
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ser: serial.Serial | None = None
        self._reader: _ReaderThread | None = None
        self._write_lock = threading.Lock()

    @property
    def is_open(self) -> bool:
        return self._ser is not None and self._ser.is_open

    def open(self, cfg: SerialConfig) -> bool:
        if self.is_open:
            return True
        try:
            self._ser = serial.Serial(
                port=cfg.port,
                baudrate=cfg.baudrate,
                bytesize=BYTESIZE_MAP[cfg.bytesize],
                parity=PARITY_MAP[cfg.parity],
                stopbits=STOPBITS_MAP[cfg.stopbits],
                rtscts=cfg.flow == "RTS/CTS",
                xonxoff=cfg.flow == "XON/XOFF",
                timeout=0.05,
                write_timeout=1,
            )
        except (serial.SerialException, ValueError, OSError) as e:
            self._ser = None
            self.error.emit(f"打开串口失败: {e}")
            return False
        self._reader = _ReaderThread(self._ser)
        self._reader.data_received.connect(self.data_received)
        self._reader.error.connect(self._on_reader_error)
        self._reader.start()
        self.opened.emit()
        return True

    def close(self):
        if self._reader:
            self._reader.stop()
            self._reader = None
        if self._ser:
            try:
                self._ser.close()
            except Exception:
                pass
            self._ser = None
            self.closed.emit()

    def write(self, data: bytes) -> bool:
        if not self.is_open:
            self.error.emit("串口未连接")
            return False
        try:
            with self._write_lock:
                self._ser.write(data)
            self.data_sent.emit(data)
            return True
        except (serial.SerialException, OSError) as e:
            self.error.emit(f"发送失败: {e}")
            return False

    def _on_reader_error(self, msg: str):
        self.error.emit(f"串口异常(设备可能已断开): {msg}")
        self.close()
