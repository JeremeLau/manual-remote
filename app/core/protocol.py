"""串口帧协议（F2=0x11 透传 433M）与 433 数据包的组包/解包。

串口帧:  90 EB | L1 | V1 | F2 | F1 | L2 | D1(n字节) | E1
  L1: 之后所有字节的总长度（V1..E1，含校验，不含帧头和 L1 自身）
  L2: 数据长度；F2=0x11 时 D1 为 433 数据包
  E1: 累加和（低 8 位）

433 数据包(9字节):  A3 A2 A1 | B2 B1 | C1 | D2 D1 | E1
  A: 设备编号  B: 通道位图(bit0=通道1)  C1: 控制位  D: 数据位  E1: 前 8 字节累加和

模组反馈: 90 EB 05 V1 11 F1 status E1，status: 0x00 成功 / 0xFF 失败
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.rf_commands import channels_from_mask, lookup_name
from app.utils import bytes_to_hex

HEAD = b"\x90\xEB"
F2_RF = 0x11
F1_TYPES = {0x01: "透传遥控器", 0x02: "透传下杆", 0x03: "透传边条", 0x04: "透传其他"}


def checksum(data: bytes) -> int:
    return sum(data) & 0xFF


def build_rf_payload(device_id: int, channel_mask: int, c1: int, d1: int, d2: int = 0) -> bytes:
    body = (device_id.to_bytes(3, "big") + channel_mask.to_bytes(2, "big")
            + bytes([c1, d2, d1]))
    return body + bytes([checksum(body)])


def build_frame(f1: int, data: bytes, version: int = 0, f2: int = F2_RF,
                include_head: bool = True) -> bytes:
    inner = bytes([version, f2, f1, len(data)]) + data
    l1 = len(inner) + 1  # +1: E1
    body = HEAD + bytes([l1]) + inner
    e1 = checksum(body if include_head else body[2:])
    return body + bytes([e1])


@dataclass
class Frame:
    raw: bytes
    version: int
    f2: int
    f1: int
    payload: bytes  # F1 与 E1 之间的内容
    ok: bool        # 校验是否通过（帧头含/不含两种算法任一通过即可）


class FrameParser:
    """流式拆帧：喂入串口原始字节，返回完整帧列表。"""

    MAX_BUF = 1024

    def __init__(self):
        self._buf = bytearray()

    def reset(self):
        self._buf.clear()

    def feed(self, data: bytes) -> list[Frame]:
        self._buf += data
        frames: list[Frame] = []
        while True:
            i = self._buf.find(HEAD)
            if i < 0:
                del self._buf[:-1]  # 保留最后一字节，可能是半个帧头
                break
            del self._buf[:i]
            if len(self._buf) < 3:
                break
            l1 = self._buf[2]
            if l1 < 4:  # 至少 V1 F2 F1 E1
                del self._buf[:2]
                continue
            total = 3 + l1
            if len(self._buf) < total:
                break
            raw = bytes(self._buf[:total])
            del self._buf[:total]
            e1 = raw[-1]
            ok = e1 == checksum(raw[:-1]) or e1 == checksum(raw[2:-1])
            frames.append(Frame(raw, raw[3], raw[4], raw[5], raw[6:-1], ok))
        if len(self._buf) > self.MAX_BUF:
            self._buf.clear()
        return frames


def describe_rf_payload(data: bytes) -> str | None:
    if len(data) != 9:
        return None
    dev = data[0:3].hex().upper()
    mask = int.from_bytes(data[3:5], "big")
    c1, d2, d1 = data[5], data[6], data[7]
    name = lookup_name(c1, d1, d2) or "未知功能"
    ok = "" if data[8] == checksum(data[:8]) else " (433校验失败)"
    return (f"设备{dev} 通道{channels_from_mask(mask)} "
            f"C1={c1:02X} D1={d1:02X} D2={d2:02X} → {name}{ok}")


def summarize_frame(f: Frame) -> tuple[str, str]:
    """用于日志显示的脱敏摘要，不含原始字节。返回 (level, 文本)，level: ok/fail/info。"""
    if not f.ok:
        return "fail", "收到回复，但校验错误"
    if f.f2 != F2_RF:
        return "info", "收到其他类型回复"
    p = f.payload
    if len(p) == 1:
        if p[0] == 0x00:
            return "ok", "回复：成功"
        if p[0] == 0xFF:
            return "fail", "回复：失败"
        return "fail", "回复：未知状态"
    if len(p) == 10:
        d = p[1:]
        name = lookup_name(d[5], d[7], d[6]) or "未知功能"
        return "info", f"收到遥控器上行：{name}"
    return "info", "收到数据"


def describe_frame(f: Frame) -> str:
    chk = "" if f.ok else " (串口帧校验失败)"
    f1_name = F1_TYPES.get(f.f1, f"F1=0x{f.f1:02X}")
    if f.f2 != F2_RF:
        return f"F2=0x{f.f2:02X} F1=0x{f.f1:02X} 数据 {bytes_to_hex(f.payload)}{chk}"
    p = f.payload
    if len(p) == 1:
        status = {0x00: "成功", 0xFF: "失败"}.get(p[0], f"未知(0x{p[0]:02X})")
        return f"模组反馈[{f1_name}] 操作{status}{chk}"
    rf = describe_rf_payload(p[1:]) if p else None
    return f"模组上行[{f1_name}] {rf or bytes_to_hex(p[1:])}{chk}"
