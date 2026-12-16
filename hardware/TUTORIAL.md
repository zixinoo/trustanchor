# TrustAnchor 硬件搭建与烧录教程

从采购到"离席自动锁屏"跑通的完整步骤。全程约 2–4 小时，不需要射频经验。

## 目录

1. [选型与采购](#1-选型与采购)
2. [硬件接线](#2-硬件接线)
3. [上电前检查](#3-上电前检查)
4. [软件环境](#4-软件环境)
5. [烧录固件](#5-烧录固件)
6. [验证测距](#6-验证测距)
7. [接入上位机](#7-接入上位机)
8. [距离标定](#8-距离标定)
9. [故障排查](#9-故障排查)

---

## 1. 选型与采购

按 `BOM.md` 选一套方案。新手直接买 **方案 A 一体化板 ×4**，不用碰 SPI 接线，成功率最高。想省成本或做自己的 PCB 再选方案 B。

- 锚点 1 个：一直插在电脑 USB 上
- 标签 3 个：分别做成 T1 / T2 / T3，随身带（钥匙扣、手表位、包里各一）

> 上限很重要：门限是 2-of-3，三个标签里任意两个在场才授权。少带一个仍能解锁，少带两个就锁屏——这正是防伪造的意义。

## 2. 硬件接线

### 方案 A（一体化板）

无需接线。板子已把 ESP32 和 DW3000 连好，只需给 3 个标签各接上电池/升压模块（A3–A6）到板子的 5V/VIN 与 GND，锚点直接 USB 供电。

### 方案 B（分立模块）

严格按 `schematic-anchor.svg` 和 `schematic-tag.svg` 接线，重点是这张对照表：

| DWM3000 引脚 | ESP32 DevKit V1 | 说明 |
|---|---|---|
| VCC | 3V3 | **只能 3.3V，接 5V 必烧** |
| GND | GND | 必须共地 |
| SPICLK | GPIO18 | 线尽量短 |
| SPIMOSI | GPIO23 | |
| SPIMISO | GPIO19 | |
| SPICSn | GPIO5 | 片选，低有效 |
| RSTn | GPIO27 | 10kΩ 上拉到 VCC |
| GPIO8/IRQ | GPIO34 | 100kΩ 下拉到 GND |
| WAKEUP | GND | 不用则接地 |

标签供电链路：**锂电池 3.7V → TP4056 → 升压到 5V → ESP32 VIN → 板载 LDO 出 3.3V → DWM3000 VCC**。

去耦：C1 100nF 与 C2 10µF 并接在 VCC/GND 之间，紧贴模块 VCC 脚。杜邦线控制在 10cm 内。

## 3. 上电前检查

**这一步不能跳过，一个 5V 接错就报废一颗 DW3000。**

1. 万用表直流档，红笔接 DWM3000 的 VCC、黑笔接 GND
2. 标签装电池、合上开关，读数必须是 **3.2–3.4V**。若读到 5V，立即断电检查升压接线
3. 锚点插 USB 后同样量一次
4. 目视检查：SPI 线无交叉短路、焊点无连锡

## 4. 软件环境

任选 Arduino IDE 或 PlatformIO，二选一。

### Arduino IDE

1. 安装 Arduino IDE 2.x
2. 文件 → 首选项 → 附加开发板管理器网址加入 `https://dl.espressif.com/dl/package_esp32_index.json`
3. 工具 → 开发板 → 开发板管理器 → 搜索 `esp32` → 安装
4. 项目 → 加载库 → 管理库 → 安装 `ArduinoJson`（6.x）
5. 安装 DW3000 驱动库：下载 NConcepts 的 `dw3000` 库 zip，菜单 项目 → 加载库 → 添加 .ZIP 库

### PlatformIO（推荐，依赖管理更干净）

在项目根目录建 `platformio.ini`：

```ini
[env:esp32]
platform = espressif32
board = esp32dev
framework = arduino
lib_deps =
    bblanchon/ArduinoJson@^6.21.0
    thotlabs/DWM3000@^1.0.0
monitor_speed = 115200
upload_speed = 921600
```

## 5. 烧录固件

仓库里的 `firmware/anchor/anchor.ino` 是骨架：串口帧格式和轮询逻辑已写好，`do_range()` 留给你的驱动实现。

### 锚点

1. 用 USB 连锚点到电脑，设备管理器确认 COM 口（Windows）
2. 打开 `anchor.ino`，实现 `do_range()`：调用你所用库的 DS-TWR（双边双向测距）接口，返回厘米值；测不到返回 -1
3. 选开发板 `ESP32 Dev Module`、对应端口，上传
4. 库例程如果自带 ping/pong 或 `doublesided_ranging`，先用官方例程验证硬件，再移植到骨架

### 标签 ×3

标签固件与锚点类似，但角色是 tag（响应测距）。你所用库的 tag 例程通常通过宏设置 ID：

```cpp
#define TAG_ID 0   // 三个标签分别改成 0 / 1 / 2
```

把 tag 例程里的设备 ID 分别设为 0、1、2，对应上位机的 T1、T2、T3。逐个烧录，烧一个贴一个标签，避免搞混。

## 6. 验证测距

打开串口监视器（115200），锚点应持续输出类似：

```json
{"v":1,"tag":"T1","d":123.4,"t":1699999999000,"seq":42}
{"v":1,"tag":"T2","d":88.1,"t":1699999999010,"seq":17}
{"v":1,"tag":"T3","d":205.6,"t":1699999999020,"seq":9}
```

**验收标准**：拿着标签从 0.5m 走到 3m，读数应平滑变化、稳定在 ±10cm 内。如果数字跳变超过 30cm，先检查去耦和线长。

## 7. 接入上位机

回到仓库根目录（`trustanchor/`）：

```bash
# 1. 生成门限 share（3 份，任意 2 份可恢复）
python -m trustanchor init-shares --secret 123456789 --k 2 --tags T1 T2 T3 --out config/shares.toml

# 2. 改 config/default.toml 的 serial_port 为锚点的 COM 口
#    dry_run 先保持 true，观察日志确认判断正确

# 3. 无硬件先跑仿真，验证逻辑链
python -m trustanchor run --simulate --dry-run

# 4. 接上真实硬件跑（仍 dry-run）
python -m trustanchor run --dry-run

# 5. 确认日志无误后，把 dry_run 改成 false，才真正锁屏
python -m trustanchor run
```

把 T1 的 share 写进 1 号标签固件、T2 给 2 号、T3 给 3 号——实际项目里 share 存在上位机配置，标签只需广播自己的 ID 和距离，门限校验在 PC 侧完成，标签不持有秘密。

## 8. 距离标定

`config/default.toml` 两个阈值决定灵敏度：

| 参数 | 默认 | 含义 |
|---|---|---|
| `near_cm` | 150 | 小于此距离算"在场" |
| `far_cm` | 250 | 大于此距离算"离席" |
| `confirm` | 3 | 连续 N 帧一致才翻转状态 |
| `arm_ms` | 3000 | 在场持续多久才授权 |
| `lock_ms` | 2000 | 离席持续多久才锁屏 |

标定方法：坐在工位上量一次真实距离，把 `near_cm` 设为该值 +20cm；站起来走到门口量一次，把 `far_cm` 设为该值 -20cm。两值之间留出 50–100cm 缓冲带防抖。误锁频繁就调大 `confirm` 或 `lock_ms`。

## 9. 故障排查

| 现象 | 可能原因 | 处理 |
|---|---|---|
| 串口无输出 | 端口选错 / 波特率不对 | 设备管理器查 COM 口，确认 115200 |
| 模块不初始化 | RST 没上拉 / VCC 电压不稳 | 加 10kΩ 上拉，万用表量 VCC |
| 距离跳变 >30cm | 去耦不足 / 杜邦线过长 | 加 100nF+10µF，线 <10cm 或降 SPI 时钟 |
| 反复锁/解锁 | 阈值贴太近 | 拉大 near/far 间距，调大 confirm |
| 标签 2 个仍不授权 | ID 与 share 不匹配 | 确认三个标签 ID 是 T1/T2/T3 |
| 误中断唤醒 | IRQ 悬空 | IRQ 加 100kΩ 下拉到 GND |
| 屏障物隔墙导致锁屏 | UWB 穿墙衰减 | 属正常，把锚点装高、天线朝工位 |
