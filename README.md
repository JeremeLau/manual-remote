# Serial Tool

基于 PySide6 + pyserial 的跨平台串口收发工具（框架版）。

## 运行

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## 打包

```bash
python build.py                  # 在目标平台上执行，产物在 dist/
```

## 433M 透传功能

“433 功能”标签页：填设备ID、勾选通道，点击功能按钮即自动组包（F2=0x11）并发送；模组上行/反馈帧会自动解析显示。

```
串口帧: 90 EB | L1 | V1 | F2=11 | F1 | L2 | 433数据包(9字节) | E1
433包 : A3 A2 A1 | B2 B1 | C1 | D2 D1 | E1
```

- 指令表在 `app/core/rf_commands.py`，新增功能只需往 `GROUPS` 里加一条 `RfCommand`。
- 组包/拆帧在 `app/core/protocol.py`。

## 目录结构

```
main.py                     入口
build.py                    PyInstaller 打包脚本
app/
  utils.py                  HEX <-> bytes 工具
  core/
    serial_manager.py       串口配置、后台读线程、SerialManager（信号驱动，与 UI 解耦）
    protocol.py             串口帧 / 433 数据包 组包与解析
    rf_commands.py          433 指令表（C1/D1/D2）
    log_writer.py           日志写文件
  ui/
    main_window.py          主窗口，连接各面板与 SerialManager
    port_panel.py           串口参数与连接按钮
    recv_panel.py           接收显示（文本/HEX/时间戳/日志）
    rf_panel.py             433 功能按钮面板
    send_panel.py           手动发送（文本/HEX/行尾/定时发送）
```

## 扩展指引

- **新功能面板**：在 `app/ui/` 新建面板，在 `MainWindow` 中加入布局并连接 `SerialManager` 的信号（`data_received` / `data_sent`）与 `write()`。
- **协议解析**：在 `core/` 新建 parser，订阅 `data_received`，处理粘包/分帧。
- **配置持久化**：可用 `QSettings` 在 `closeEvent` 保存、启动时恢复面板参数。

## 平台注意

- Linux：用户需在 `dialout` 组（`sudo usermod -aG dialout $USER`），否则无权限打开串口。
- macOS：优先使用 `/dev/cu.*` 设备。
- Windows：COM 口号大于 9 时 pyserial 已自动处理。
