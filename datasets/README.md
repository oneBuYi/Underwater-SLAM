# 数据集目录

## EuRoC

每条 EuRoC 序列使用独立目录，原始 ROS 1 bag 和转换后的 ROS 2 bag 按格式存放。

```text
EuRoC/
└── MH_01_easy/
    ├── ros1/
    │   └── MH_01_easy.bag
    └── ros2/
        ├── MH_01_easy.db3
        └── metadata.yaml
```

回放时将整个 `ros2/` 目录传给 `ros2 bag play`。Git 忽略 `EuRoC/*/ros1/` 和 `EuRoC/*/ros2/` 里的数据文件。

## PierHarbor

### 场景检查

`scripts/diagnostics/check_pierharbor.py` 为每次运行创建独立目录，例如 `PierHarbor_Check_001/camera/000000.png`。一张 PNG 对应一帧实际收到的左目图像，文件名是帧序号。IMU、位姿和速度可在本次运行的终端日志中查看。

### 正式采集约定

后续采集脚本按以下结构保存一次序列：

```text
PierHarbor_Sequence_001/
├── camera/
│   ├── 000000.png
│   └── timestamps.csv
├── imu/
│   └── imu.csv
├── ground_truth/
│   └── groundtruth.csv
└── metadata/
    ├── sensor_config.json
    └── camera_calibration.yaml
```

`timestamps.csv` 的列为 `timestamp_ns,filename`。图像、IMU 与真值均使用同一仿真时钟，各自按新样本到达时的仿真时间记录。元数据保存本次实际使用的传感器配置和相机标定参数。

Git 忽略本目录下生成的 `PierHarbor_Check_*` 和 `PierHarbor_Sequence_*` 目录。需要随仓库分享的少量示例可单独放入 `datasets/examples/`。
