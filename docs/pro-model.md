# Burger Pro 实车几何基线与验收

本轮针对 A2M12 与 D435i 的安装、坐标、视场和软件入口整理。[三维手册与测量档案](pro-atlas.html)记录了本车的挡板粗测、地面拟合、CameraInfo 和未校准项。下载后用浏览器离线打开。旧结果中的 182 mm 扫描面和 195 mm 相机高度已不能代表本模型，更不能当作实车真值。

## 这次依据什么

- 用户侧照标注雷达顶离地 21.5 cm、可见壳体高 3.8 cm。将二者用作水平安装时的外壳约束，壳中心 0.196 m，壳底 0.177 m。
- 俯视标注 8 cm 暂解释为雷达旋转轴到相机正面沿前后方向的距离。它不是 SDK 的镜头间距。若端点含义不同，改 `camera.front_from_lidar_x`。
- 横向 6 cm 的蓝线看起来从雷达中部量至右边缘，端点不能确定。本轮没有把它写成车体偏移或半宽。
- [整车厂商介绍](http://rosrobot.cn/?id=621)与[硬件页](http://rosrobot.cn/?id=622)说明该机使用 A2M12 与 D435i。
- [A2 规格页](https://www.slamtec.com/en/Lidar/A2Spec)列出 A2M12 名义量程 0.2–12 m、16 kHz。配置取 10 Hz、1800 等间隔射线，与实车驱动角度补偿后的 `/scan` 槽位数一致；名义 16 kHz 对应约 1600 个原始测量每圈，1800 是驱动重采样后的输出格点，仍不等于 1800 个独立有效回波。名义壳高 41 mm 与用户标注 38 mm 有差异，保留用户可见壳体高度，不强行合并成精确机械尺寸。
- 只读 SSH 检查了实车 realsense-ros 1d49b365 的 `_d435.urdf.xacro`。D435i 复用 D435 外壳，尺寸 25.05 × 90 × 25 mm；名义深度参考在 `camera_link`，相对玻璃后退 4.2 mm，玻璃相对前面板后退 0.1 mm。外壳中心横向比深度根帧偏右 17.5 mm。这些是 SDK 名义值，设备实际内部外参仍以运行驱动为准。

## 可用初值与未知值

唯一新增参数表是 `turtlebot3_pro_description/urdf/pro_geometry.yaml`。

| 参数 | 本轮值 | 状态 |
|---|---|---|
| 雷达壳顶 / 可见壳高 | 215 / 38 mm | 照片标注，尚未独立复测 |
| 雷达扫描面高 | 206 mm | 三个板底转折读数的水平等效近似，非旋转轴截距 |
| 雷达 x / y | −32 / 0 mm | 继承底盘近似，未测轮轴到旋转轴 |
| 相机正面到雷达轴前向差 | 80 mm | 对标注端点的暂定解释 |
| 相机深度根帧 x / y / z | 43.7 / 17.5 / 173.8 mm | x、y 为安装假设与 SDK 推导，z 为三轮地面拟合近似 |
| 相机 RPY | +0.18° / +0.41° / 0° | 地面估计，正俯仰向下；yaw 假定。雷达水平建模，不据手测推断整圈倾角 |
| 对齐彩色深度视场 | 垂直 42.9345°，水平约 55.3342° | 真机 640 × 480 aligned-depth CameraInfo 推导。原始未对齐深度视场不同 |
| 深度有效范围 | 0.30–3.0 m | 保守测试设置，不是 D435i 完整规格 |
| 质量、惯量、轮距、摩擦 | 继承 Burger / 旧模型 | Jetson 与电池附加质量未测，禁止据此声称真实停车距离 |

## 真机标定怎么做

### 雷达扫描面高度

把车放在水平硬地，保持轮胎正常承重。用一块宽约 30 cm、平整不反光的竖板，板面朝车，正前方背景比板远至少 30 cm。量雷达轴到板面的水平距离。板顶高过 25 cm，板底悬空，支撑放到检测扇区外。抬高板底前先确认正前方 ±1° 能稳定读到板，撤板能稳定读到背景。不要将无效回波当作越过板底。

从板底离地 18 cm 开始，向上调至约 23 cm。在回波从板面切换到背景的位置改用 1–2 mm 步距，上下各重复三次，记下稳定命中板面和稳定看到背景的高度区间。它是该距离处的有效光束高度。建议在 0.5 m、1.0 m、1.5 m 各测一组，用高度对距离做直线拟合。截距估计雷达轴处的扫描高度，斜率反映前向倾斜。若三处差异超出重复误差，不能直接把任意一次板底高度写成 `lidar.scan_z`。

### D435i 深度光心高度与俯仰

先让车前 0.3–1.6 m 露出大块平整、有纹理的实际地面，移走纸箱、台阶和垫子。使用原始深度 `image_rect_raw` 和同名空间的 CameraInfo，16UC1 毫米转米后按内参反投影。只用有效深度点拟合平面，并核对拟合区域确实是车轮所在的地面。光心到平面的垂距给出离地高度。深度光学系 x 右、y 下、z 前，把单位法向指向地面，取其 z 分量的反正弦得到向下为正的俯角。换位置复测，并用竖尺量地面到深度镜头中心的高度作交叉检查。不要用外壳顶高代替光心高。

拟合失败时先改善地面可见性，或在不同距离用已知位置的竖直标定板做 PnP。若用彩色图求解，必须通过驱动发布的内部 TF 转换到 `camera_link`，不能把彩色光心高度直接当深度光心高度。`camera.center_z` 和 `lidar.scan_z` 均以地面为基准，填写米，`camera.rpy` 用弧度。地面拟合无法单独求出水平偏移和偏航角。改完后需重新同步模型、构建并验收。

### CameraInfo 与视场角

在配置的分辨率和帧率下读取 CameraInfo。D435i 的原始深度与对齐深度用的是不同相机内参。使用 `/camera/aligned_depth_to_color/image_raw` 时，应配套 `/camera/aligned_depth_to_color/camera_info`。本次真机 640 × 480 实测对齐流的 `frame_id` 为 `camera_color_optical_frame`，`fx=610.3619`、`fy=610.2983`、`cx=319.3030`、`cy=247.6867`。推得水平视场约 55.3342°、垂直视场约 42.9345°，已写入仿真参数。原始深度流的 CameraInfo 不同，不能混用。完整读数见 [真机采集记录](pro-hardware-capture.md)。

分辨率、帧率、固件、对齐目标或相机设置变化后重新读取 CameraInfo。`D=0` 仅表示这条图像流报告的畸变参数为零或已校正，不能把它套给未经校正的原始图像。

外壳碰撞体和传感器原点分开。现在相机外壳前面 x=48 mm，相机深度参考 x=43.7 mm；二者不能混作同一个关节中心。相机圆端外壳、面板、四个镜窗及雷达多段转台和窗口由 pro_visuals.xacro 生成，仅供显示；碰撞仍为盒与圆柱。前面板位置按未旋转名义尺寸表述。

## 模型生成与构建

```bash
source /opt/ros/humble/setup.bash
cd ~/turtlebot3_ws/src/turtlebot3_pro
python3 -B tools/sync_pro.py --write
python3 -B tools/sync_pro.py
python3 -B tools/test_pro_geometry.py
gz sdf -k turtlebot3_pro_gazebo/models/turtlebot3_burger_pro/model.sdf
cd ~/turtlebot3_ws
colcon build --packages-select turtlebot3_pro_description turtlebot3_pro_bringup turtlebot3_pro_gazebo
source install/setup.bash
```

`sync_pro.py` 默认只检查，不写入。`--write` 同步手册内的模型快照，历史实测段仅在重新测量后手工更新。实车使用整套 description 包，包括 pro_visuals.xacro，勿只复制单个 Xacro。它从 Xacro 展开仿真用 URDF，再将各 link 的实际模型坐标、形状、惯性和传感器参数同步到 SDF。它只支持当前这棵 base_link 下的机械链，不是任意机器人描述的转换器。

SDF 1.6 的 link pose 相对 model，joint pose 相对 child。原模型把一部分平移放在关节，另一部分放在 link，造成坐标不一致。现在所有 link pose 从 URDF 累计，joint pose 归零。轮胎底部在名义地面，后支撑统一为原 SDF 的 5 mm 球，机体 box 高与 URDF 的 143 mm 一致。SDF 的惯量统一成 URDF 同一套值，仅解决内部矛盾，不能据此宣称动力学已校准。

`camera_depth_optical_frame` 采用标准光学坐标，仿真图像、点云和内参使用它。Gazebo 的相机光线仍朝局部 +X，不能把光学帧旋转再应用一次。仿真使用单一理想对齐 RGB-D 相机，不模拟真实双目、RGB 与深度视差或材质漏检。

## 软件入口别混用

| 用途 | 入口 | 是否启动电机节点 |
|---|---|---|
| Gazebo 本体 | `ros2 launch turtlebot3_pro_gazebo sim_all.launch.py gui:=false` | 只启动仿真插件，必须与实车隔离 ROS 域 |
| 只有描述与安装 TF | `ros2 launch turtlebot3_pro_bringup description_only.launch.py` | 否 |
| 真实相机与雷达采集 | `ros2 launch turtlebot3_pro_bringup sensors_only.launch.py` | 否，但会打开相机、转动雷达 |
| 描述并且采集 | 上一条加 `publish_description:=true` | 否，仅在没有其他底盘 TF 发布者时使用 |

硬件版 Xacro 默认 `sim_optical:=false`，只发布基座到 camera_link 安装变换。RealSense 驱动负责内部光学帧。仿真静态 URDF 是 `sim_optical:=true` 的展开结果，不可把这个仿真文件直接交给实车与 RealSense 重复发布内部 TF。

`sensors_only` 按需加载可选驱动。只装了 `rplidar_ros` 时加 `start_camera:=false`，只装了 `realsense2_camera` 时加 `start_lidar:=false`。真实相机配置存放于 `turtlebot3_pro_bringup/config/d435i_capture.yaml`，默认请求彩色和深度均为 640 × 480、15 Hz，打开深度对齐，关闭时域滤波和空洞填充。实车对齐图像请读取消息头的 frame_id 和对应 CameraInfo，不能直接套用仿真光学帧或焦距。

旧 `bringup.launch.py`、旧 RTAB-Map 传感器入口保留兼容，不作为本轮采集入口。车端还有同名但内容不同的旧真机 bringup，会启动 OpenCR。不要凭文件名判断是否会控制底盘。`sensors_only` 不改变已运行的其他进程，使用前仍需确认无人发布运动命令。

## 隔离验收

```bash
source /opt/ros/humble/setup.bash
source ~/turtlebot3_ws/install/setup.bash
cd ~/turtlebot3_ws/src/turtlebot3_pro
xvfb-run -a python3 -B tools/check_pro_sim.py
```

脚本只修改自身和子进程的网络环境，用独立本机 DDS 域、随机 Gazebo 端口和临时场景，删除测试实体的运动插件，不创建速度发布器。退出清理它自己启动的进程，不用 pkill。测试需要 `rmw_cyclonedds_cpp`、Xvfb、NumPy、Gazebo Classic，纯几何测试另需 SciPy。ROS 的默认大分片在本 WSL 丢大图，测试限定 UDP 分片 1280 B 处理，不修改全机 sysctl。

场景中低板高 100 mm、正面 x=0.6 m，高板同距离但侧向偏置，后墙正面 x=1.5 m。雷达正前方应越过低板看到后墙，理论距离 1.532 m。相机中心应看到后墙，水平安装近似深度 1.4563 m，图像下方应看到低板，水平安装近似深度 0.5563 m。脚本检查扫描、图像尺寸与编码、光学帧、焦距和指定区域的深度中位数。允许少量测距噪声和模型落地偏差。[一次仿真记录](pro-model-test.txt)仅用于核对默认模型的内部几何与消息。实车误差和制动距离需单独测量。

## 真机软件与采集检查

- ARM64 真机上已在独立工作区运行两个入口，读取传感器并检查静态 TF，未启动底盘或发送运动指令。实测数据与限制见[采集记录](pro-hardware-capture.md)。
- 安装的 apt librealsense 为 2.56.4，`/usr/local/lib` 另有 2.57.5；源码驱动 4.57.4，其相机库 NEEDED 指向 librealsense2.so.2.57。不要混用 apt 的相机节点和源码的动态库路径。可在车端以 `ros2 pkg prefix realsense2_camera`、`readelf -d` 查实际来源。
- 安装了 `realsense2_description`，有名义相机内部几何，不能提供你这辆车上的安装外参。没找到独立的已标定整车外参记录。
- 旧版车端启动文件曾暂定相机 x=12、z=165 mm，缺少标定依据。迁移时需核对当前机器实际使用的 TF 来源。

## 将来迁移到原工作区之前

车端已使用独立验证 overlay，更新说明见三维手册。后续更换工作区时先结束自己的采集和导航，完整备份原仓库，尤其未提交文件。`git pull` 不会替你保留冲突文件。推荐在车端另建 Git worktree 或新目录检出本次验收提交，在单独 install 前缀构建描述、bringup 和 Gazebo 包。先展开 Xacro 检查，再用 `--show-args` 看入口，最终才由操作者决定是否启用传感器。

若采用当前仓库原地更新，先用 `git diff` 保存补丁与未跟踪文件清单，再 `git stash push --include-untracked`；切换到验收提交后，不要立刻 `stash pop` 把旧启动文件覆盖回来。先比较旧真机启动和新只读采集入口的差异。这些迁移操作未在车端执行。

回滚本轮模型时检出之前的提交并重新构建对应包，不能只回滚源码而继续加载旧 install。更换传感器或重新固定支架后重新测量，生成新的参数版本并重跑验收。
