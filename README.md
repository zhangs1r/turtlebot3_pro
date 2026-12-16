# turtlebot3_pro

## Burger Pro 模型与静态采集

[模型参数、依据和验收步骤](docs/pro-model.md) · [本次 Gazebo 读数](docs/pro-model-test.txt) · [安装参数表](turtlebot3_pro_description/urdf/pro_geometry.yaml)

**[整车三维标定手册 · 单文件离线版](docs/pro-atlas.html)**（下载原文件，用浏览器打开）。雷达取水平等效高度 206 mm；深度参考 173.8 mm，横滚 +0.18°、俯仰 +0.41°，偏航未测。实测记录、参数来源和模型限制见手册。修改安装参数后，按验收步骤同步 URDF 和 SDF 并重新构建。请将仿真和实车放在不同的 ROS 域。

- 只看安装 TF 用 `ros2 launch turtlebot3_pro_bringup description_only.launch.py`。它只启动 robot_state_publisher。
- 采集实车数据用 `ros2 launch turtlebot3_pro_bringup sensors_only.launch.py`。默认打开相机和雷达，不启动 OpenCR 或速度桥。已有底盘 TF 时保留默认设置，无其他 TF 发布者时可加 `publish_description:=true`。
- D435i 采集配置在 `turtlebot3_pro_bringup/config/d435i_capture.yaml`。它以真机 CameraInfo 验证过的 640 × 480、15 Hz 彩色与深度流为默认值。

[Gazebo 实际外观预览](docs/pro-gazebo-preview.png) · [真机检查脚本说明](tools/hardware/README.md)

## 软件包

这是一个聚合仓库，包含你当前 TurtleBot3 Pro 相关的 7 个 ROS 2 包：

- `turtlebot3_pro_bringup`：本体描述/TF 启动，含 `Twist -> TwistStamped` 桥接。
- `turtlebot3_pro_deploybot`：部署相关启动与脚本。
- `turtlebot3_pro_description`：URDF/xacro 机器人模型描述。
- `turtlebot3_pro_gazebo`：Gazebo 仿真模型与仿真 launch。
- `turtlebot3_pro_nav2map`：Nav2 地图/导航相关桥接与启动。
- `turtlebot3_pro_rtabslam`：RTAB-Map SLAM + Nav2 集成启动。
- `turtlebot3_pro_drl_exploration`：论文 DRL 探索策略在 Cartographer + Nav2 上的迁移包。

## 目录结构

```text
turtlebot3_pro/
├── turtlebot3_pro_bringup
├── turtlebot3_pro_deploybot
├── turtlebot3_pro_description
├── turtlebot3_pro_drl_exploration
├── turtlebot3_pro_gazebo
├── turtlebot3_pro_nav2map
└── turtlebot3_pro_rtabslam
```

## 编译（工作空间根目录执行）

```bash
cd ~/turtlebot3_ws
colcon build --packages-select \
  turtlebot3_pro_bringup \
  turtlebot3_pro_deploybot \
  turtlebot3_pro_description \
  turtlebot3_pro_drl_exploration \
  turtlebot3_pro_gazebo \
  turtlebot3_pro_nav2map \
  turtlebot3_pro_rtabslam
source install/setup.bash
```

## 常用启动

- 仿真 + RTAB-Map + Nav2（Nav2 直出 `/cmd_vel`）：

```bash
ros2 launch turtlebot3_pro_rtabslam sim_rtabmap_nav2_cmdvel.launch.py
```

- 仿真 + Cartographer + Nav2 + DRL 探索（本次新增）：

```bash
ros2 launch turtlebot3_pro_drl_exploration drl_cartographer_explore.launch.py
```

- 仅本体 bringup（含 `/cmd_vel_in` Twist 输入桥接到 `/cmd_vel` TwistStamped）：

```bash
ros2 launch turtlebot3_pro_bringup bringup.launch.py
```

## 说明

- 本仓库是“多包聚合仓库”，`ros2 launch` 时请使用包名（例如 `turtlebot3_pro_rtabslam`），不要用目录名。
- 若你修改了包结构或 launch，建议重新执行一次 `colcon build` 并 `source install/setup.bash`。
