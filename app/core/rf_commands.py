"""433M 射频指令表（来自《433M射频通用协议 V2.3》第 7 章）。

每条指令 = (C1 控制位, D1 数据位, D2 数据位)。
param 表示该指令存在可由用户输入的参数:
  None      固定值
  "percent" D1 = 百分比 0~100（用户模式 C1=0x03）
  "angle"   D1 = 0~255 角度系数（群控 C1=0xEE）
  "sensor"  D2 = 传感器类型 1风/2雨/3光（C1=0x07）
"""
from __future__ import annotations

from dataclasses import dataclass, field

SENSOR_TYPES = {1: "风传感器", 2: "雨传感器", 3: "光传感器"}


@dataclass(frozen=True)
class RfCommand:
    name: str
    c1: int
    d1: int = 0
    d2: int = 0
    param: str | None = None
    danger: bool = False  # 危险操作，发送前弹窗确认


@dataclass(frozen=True)
class RfGroup:
    title: str
    commands: list[RfCommand] = field(default_factory=list)
    single_channel: bool = False  # 协议要求：设置模式每次仅允许单个通道


C = RfCommand

GROUPS: list[RfGroup] = [
    RfGroup("用户模式", [
        C("上行", 0x01, 0x01), C("下行", 0x01, 0x02), C("暂停", 0x01, 0x03),
        C("运行到第三位置", 0x01, 0x04), C("添码", 0x01, 0x05),
        C("左调光", 0x01, 0x07), C("右调光", 0x01, 0x08),
        C("行程百分比", 0x03, 0, 0x00, "percent"),
        C("增加百分比", 0x03, 0, 0x01, "percent"),
        C("减少百分比", 0x03, 0, 0x02, "percent"),
    ]),
    RfGroup("设置模式", [
        C("上行", 0x02, 0x01), C("下行", 0x02, 0x02), C("暂停", 0x02, 0x03),
        C("运行到第三位置", 0x02, 0x04), C("添码/删码", 0x02, 0x05),
        C("左调光", 0x02, 0x07), C("右调光", 0x02, 0x08),
        C("设置/删除上行程", 0x06, 0x11), C("设置/删除下行程", 0x06, 0x12),
        C("设置/删除第三行程", 0x06, 0x13), C("换向", 0x06, 0x14),
        C("运行速度增加", 0x06, 0x16), C("运行速度减小", 0x06, 0x17),
        C("删除全部遥控器", 0x06, 0x18, danger=True),
        C("清除所有行程/行程校准", 0x06, 0x19, danger=True),
        C("复制遥控器", 0x06, 0x21), C("配网模式", 0x06, 0x22),
        C("切换闪灯模式", 0x06, 0x23),
        C("恢复出厂设置", 0x06, 0xFE, danger=True),
    ], single_channel=True),
    RfGroup("产测模式", [
        C("上行", 0x02, 0x01), C("下行", 0x02, 0x02), C("暂停", 0x02, 0x03),
        C("获取 RSSI", 0x06, 0x81), C("进入睡眠", 0x06, 0x82),
        C("进入深度睡眠仓储模式", 0x06, 0x83),
        C("删掉自己进入深度睡眠仓储模式", 0x06, 0x84),
        C("恢复出厂设置", 0x06, 0x85, danger=True),
    ]),
    RfGroup("风光雨传感器", [
        C("心跳包", 0x07, 0x00, param="sensor"),
        C("风上行(阈值)", 0x07, 0x11, 1), C("风下行(阈值)", 0x07, 0x12, 1),
        C("光上行(阈值)", 0x07, 0x21, 3), C("光下行(阈值)", 0x07, 0x22, 3),
        C("雨上行(阈值)", 0x07, 0x31, 2), C("雨下行(阈值)", 0x07, 0x32, 2),
        C("P2短按 上行", 0x07, 0x41, param="sensor"),
        C("P2短按 下行", 0x07, 0x42, param="sensor"),
        C("P2短按 停止", 0x07, 0x43, param="sensor"),
        C("P2长按2s 对码/删码", 0x07, 0x45, param="sensor"),
    ]),
    RfGroup("厂测", [
        C("上行", 0xFF, 0x01), C("下行", 0xFF, 0x02), C("暂停", 0xFF, 0x03),
        C("左调光", 0xFF, 0x07), C("右调光", 0xFF, 0x08),
    ]),
    RfGroup("群控", [
        C("继续运行(角度系数)", 0xEE, 0, 0x01, "angle"),
        C("反向运行(角度系数)", 0xEE, 0, 0x02, "angle"),
        C("立即停止", 0xEE, 0, 0x01),
    ]),
]


def lookup_name(c1: int, d1: int, d2: int) -> str | None:
    """根据收到的 (C1, D1, D2) 反查功能名。"""
    for g in GROUPS:
        for c in g.commands:
            if c.c1 != c1:
                continue
            if c.param in ("percent", "angle"):
                ok = c.d2 == d2
            elif c.param == "sensor":
                ok = c.d1 == d1
            else:
                ok = c.d1 == d1 and c.d2 == d2
            if ok:
                return f"{g.title}/{c.name}"
    return None


def channels_from_mask(mask: int) -> list[int]:
    return [i + 1 for i in range(16) if mask >> i & 1]
