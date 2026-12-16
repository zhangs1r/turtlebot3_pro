# 已在这台车使用的检查脚本

这些文件保留当时真机隔离工作区 checks 中的脚本，便于以后复现与改进。它们依赖该机器已存在的目录结构，不能未经核对直接作为任意机器的部署器。

- env.bash 加载 Humble、原工作区和隔离 overlay，使用域 74、localhost。请在新终端 source，勿用同一终端继续启动原底盘。
- verify.bash 先检查已运行节点，短暂启动传感器与描述，调用 probe.py 后关闭本次启动的进程。它不会录包，不启动底盘。部署时需复制整组脚本到隔离工作区 checks。
- probe.py 订阅已有 7 路消息，检查帧格式和时间戳，打印 TF。默认尝试从原始深度恢复地面，带板距参数时只检查激光。
- front_range.py 仅读取 /scan，默认持续输出 0° 和 ±1° 统计。带实测雷达到板距，例如 0.57，统计约 4 秒后结束。帧必须为 base_scan，重复发布或数据不足会报错。容差 5 cm，背景需比板远 20 cm，80% 为辅助稳定阈值，非厂商精度。

离线检查用 `python3 tools/test_hardware_math.py`，它只提取数值函数测试，不启动 ROS 或硬件。网页测试用 `python3 tools/test_pro_atlas.py`，需要 Python Playwright 和 Chromium。

本仓库安装包与 checks 是两套位置。ROS 包构建不会自动复制 checks。车端原工作树与驱动源码的未提交内容保留，依赖安装状态见 docs/pro-hardware-capture.md。使用完整 description 包，包含 pro_visuals.xacro；真实 RealSense 驱动负责内部光学帧。
