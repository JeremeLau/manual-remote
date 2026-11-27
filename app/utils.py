"""通用工具函数。"""
import re


def bytes_to_hex(data: bytes) -> str:
    """b'\\x01\\xAB' -> '01 AB '"""
    return "".join(f"{b:02X} " for b in data)


def hex_to_bytes(text: str) -> bytes:
    """'01 ab,0xCD' -> b'\\x01\\xab\\xcd'。非法输入抛 ValueError。"""
    cleaned = re.sub(r"0x|[\s,;:-]", "", text, flags=re.IGNORECASE)
    if not cleaned:
        return b""
    if len(cleaned) % 2:
        raise ValueError("HEX 长度必须为偶数")
    return bytes.fromhex(cleaned)
