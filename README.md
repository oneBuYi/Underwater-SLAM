# Underwater-SLAM

本项目使用 Windows 上的 HoloOcean 生成水下仿真数据，并在 Ubuntu 22.04 虚拟机中用 ROS 2 Humble 复现 VINS-Mono。VINS-Mono 已编译通过，下一步用 EuRoC 数据建立运行基线。

## Windows 场景检查

本机使用名为 `holoocean` 的 Conda 环境，Python 版本为 3.11.18。HoloOcean 2.4.0 客户端从本地源码安装，PierHarbor 来自对应版本的 Ocean 场景包。重建环境时，先安装该版本客户端及 Ocean 场景包，再用 `python -m pip install -r requirements.txt` 补齐脚本依赖。

在仓库根目录运行：

```powershell
conda activate holoocean
python scripts/diagnostics/check_pierharbor.py
```

脚本读取 [PierHarbor 场景配置](config/PierHarbor/PierHarbor-HoveringCamera.json)，以 60 ticks/s 运行 200 步。该运行参数覆盖配置中的 30 ticks/s，使左目 5 Hz、IMU 30 Hz 和 DVL 20 Hz 均能按整数步采样。

每次运行会在 `datasets/PierHarbor_Check_NNN/camera/` 生成一组左目 PNG 图像，编号从 `001` 开始。终端每 20 步打印最近收到的 IMU、位置和速度，结束时打印图像总数。检查记录和后续正式采集的数据格式见[数据集说明](datasets/README.md)。

## Ubuntu 编译 VINS-Mono

ROS 2 工作区是 `ros2_ws/`，VINS-Mono 以 Git 子模块放在 `ros2_ws/src/VINS-MONO-ROS2/`。克隆主仓库后，在仓库根目录执行 `git submodule update --init --recursive`，从 fork 拉取主仓库记录的 VINS-Mono 版本。

编译环境为 Ubuntu 22.04、ROS 2 Humble Desktop、Ceres 2.0、OpenCV 4.5 和 Eigen 3.4。配置好 Humble 软件源后，可以通过 APT 安装依赖。

```bash
sudo apt install ros-humble-desktop build-essential cmake \
  python3-colcon-common-extensions libceres-dev libopencv-dev libeigen3-dev \
  libboost-filesystem-dev libboost-program-options-dev libboost-system-dev
```

Humble 兼容补丁基于 `dongbo19/VINS-MONO-ROS2` 的上游提交 `4c3cf08`，保存在 fork 的 `ros2_humble` 分支。 [VINS-Mono fork](https://github.com/oneBuYi/VINS-MONO-ROS2/tree/ros2_humble)

从主仓库根目录启动低并发编译。

```bash
cd ros2_ws
source /opt/ros/humble/setup.bash
MAKEFLAGS=-j1 colcon build --symlink-install --executor sequential
```

`--executor sequential` 每次构建一个 ROS 包，`MAKEFLAGS=-j1` 每次执行一个 Make 任务。8 GB 虚拟机上已用这组并发限制完成 7 个包的增量编译。编译日志位于 `ros2_ws/log/latest_build/`，各包的编译诊断可查看对应的 `stderr.log`。如果终端在编译中消失，可以用 `journalctl -u systemd-oomd --since '30 min ago' --no-pager` 按时间核对系统记录。

## EuRoC 运行基线

准备 `MH_01_easy`，将原始 ROS 1 bag 放在 `datasets/EuRoC/MH_01_easy/ros1/`，用 Rosbags 转换后的 ROS 2 bag 放在同一序列的 `ros2/` 目录。用 `ros2 bag info datasets/EuRoC/MH_01_easy/ros2` 确认录包包含 `/cam0/image_raw` 和 `/imu0`。 [EuRoC 数据下载](https://projects.asl.ethz.ch/datasets/euroc-mav/) · [Rosbags 转换文档](https://ternaris.gitlab.io/rosbags/topics/convert.html)

从主仓库根目录打开三个终端，每个终端先执行 `source ros2_ws/install/setup.bash`。然后按顺序在三个终端分别运行以下命令，观察 RViz2 中是否出现持续更新的估计轨迹。

```bash
ros2 launch feature_tracker vins_feature_tracker.launch.py
ros2 launch vins_estimator euroc.launch.py
ros2 bag play datasets/EuRoC/MH_01_easy/ros2
```
