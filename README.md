# Underwater-SLAM

本项目使用 Windows 上的 HoloOcean 生成水下仿真数据，后续在 Ubuntu 22.04 虚拟机中用 ROS 2 复现 VINS-Mono。当前入口用于检查 PierHarbor 场景、左目图像和运动传感器。

## Windows 场景检查

本机使用名为 `holoocean` 的 Conda 环境，Python 版本为 3.11.18。HoloOcean 2.4.0 客户端从本地源码安装，PierHarbor 来自对应版本的 Ocean 场景包。重建环境时，先安装该版本客户端及 Ocean 场景包，再用 `python -m pip install -r requirements.txt` 补齐脚本依赖。

在仓库根目录运行：

```powershell
conda activate holoocean
python scripts/diagnostics/check_pierharbor.py
```

脚本读取 [PierHarbor 场景配置](config/PierHarbor/PierHarbor-HoveringCamera.json)，以 60 ticks/s 运行 200 步。该运行参数覆盖配置中的 30 ticks/s，使左目 5 Hz、IMU 30 Hz 和 DVL 20 Hz 均能按整数步采样。

每次运行会在 `datasets/PierHarbor_Check_NNN/camera/` 生成一组左目 PNG 图像，编号从 `001` 开始。终端每 20 步打印最近收到的 IMU、位置和速度，结束时打印图像总数。检查记录和后续正式采集的数据格式见[数据集说明](datasets/README.md)。
