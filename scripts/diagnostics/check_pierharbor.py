import json
from itertools import count
from pathlib import Path

import holoocean
import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config" / "PierHarbor" / "PierHarbor-HoveringCamera.json"
SENSOR_NAMES = [
    "LeftCamera",
    "IMUSensor",
    "PoseSensor",
    "VelocitySensor"
]

def create_camera_directory():
    datasets = PROJECT_ROOT / "datasets"
    for number in count(1):
        run_dir = datasets / f"PierHarbor_Check_{number:03d}"
        try:
            run_dir.mkdir(parents=True)
        except FileExistsError:
            continue
        camera_dir = run_dir / "camera"
        camera_dir.mkdir()
        return camera_dir

def get_sensor_dict(state):
    """兼容单机器人和多机器人状态结构"""

    if any(k in state for k in SENSOR_NAMES):
        return state

    for value in state.values():
        if isinstance(value, dict):
            if any(k in value for k in SENSOR_NAMES):
                return value

    return state


def check_scene(env):
    env.reset()
    camera_dir = create_camera_directory()
    print("Camera directory:", camera_dir)
    command = np.array([0, 0, 0, 0, 10, 10, 10, 10], dtype=np.float32)
    latest = {}
    camera_count = 0

    for i in range(200):

        # 推进仿真
        raw_state = env.step(command)

        # 获取当前传感器字典
        sensors = get_sensor_dict(raw_state)

        # 更新缓存
        for name in SENSOR_NAMES:
            if name in sensors:
                latest[name] = np.asarray(
                    sensors[name]
                ).copy()
        if "t" in raw_state:
            latest["t"] = raw_state["t"]
        elif "t" in sensors:
            latest["t"] = sensors["t"]

        # 检查本次是否产生了新图像
        new_camera = "LeftCamera" in sensors

        if new_camera:
            image = latest["LeftCamera"]

            # RGBA 转 RGB
            if image.ndim == 3 and image.shape[-1] == 4:
                image = image[:, :, :3]

            Image.fromarray(
                image.astype(np.uint8)
            ).save(
                camera_dir / f"{camera_count:06d}.png"
            )

            camera_count += 1

        # 每隔20个仿真步骤输出一次
        if i % 20 == 0:

            print(f"\n========== Step {i} ==========")
            print("Current keys:", list(sensors.keys()))
            print("New camera frame:", new_camera)
            print("Camera frames saved:", camera_count)

            if "IMUSensor" in latest:
                imu = latest["IMUSensor"]
                print("Acceleration:", imu[0])
                print("Angular velocity:", imu[1])

            if "PoseSensor" in latest:
                pose = latest["PoseSensor"]
                print("Position:", pose[:3, 3])

            if "VelocitySensor" in latest:
                print("Velocity:", latest["VelocitySensor"])

            if "t" in latest:
                print("Simulation time:", latest["t"])

    print("\nSimulation finished!")
    print("Total camera frames:", camera_count)


if __name__ == "__main__":
    with CONFIG_PATH.open(encoding="utf-8") as config_file:
        scenario = json.load(config_file)
    scenario["package_name"] = "Ocean"
    try:
        with holoocean.make(scenario_cfg=scenario, ticks_per_sec=60) as env:
            check_scene(env)
    except KeyboardInterrupt:
        print("\nSimulation interrupted.")
        raise SystemExit(130)
