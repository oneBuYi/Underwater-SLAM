"""Collect a synchronized monocular/IMU sequence in the Windows PierHarbor simulator."""

import argparse
import csv
import json
import math
from contextlib import ExitStack
from importlib.metadata import version
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory

import holoocean
import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[2]
SCENE = ROOT / "config" / "PierHarbor" / "PierHarbor-HoveringCamera.json"
DATASETS = ROOT / "datasets"
TICK_HZ = 100
CAMERA_HZ = 20
THRUSTERS = [0, 0, 0, 0, 10, 10, 10, 10]


def collection_scenario():
    scenario = json.loads(SCENE.read_text(encoding="utf-8"))
    scenario.update(package_name="Ocean", ticks_per_sec=TICK_HZ)
    agent = next(a for a in scenario["agents"] if a["agent_name"] == scenario["main_agent"])
    sensors = {s.get("sensor_name", s["sensor_type"]): s for s in agent["sensors"]}
    camera = sensors["LeftCamera"]
    camera["Hz"] = CAMERA_HZ
    camera["configuration"]["FovAngle"] = 90
    # A colocated pose sensor measures the camera mount in the simulator's world frame.
    camera_pose = {k: camera[k] for k in ("socket", "location", "rotation") if k in camera}
    camera_pose.update(sensor_type="PoseSensor", sensor_name="LeftCameraPose", Hz=CAMERA_HZ)
    agent["sensors"] = [camera, camera_pose]
    for name in ("IMUSensor", "PoseSensor", "VelocitySensor"):
        sensors[name]["Hz"] = TICK_HZ
        agent["sensors"].append(sensors[name])
    return scenario, camera


def save_calibration(path, camera, imu_pose, camera_pose, timestamp):
    config = camera["configuration"]
    width, height = config["CaptureWidth"], config["CaptureHeight"]
    hfov = math.radians(config["FovAngle"])
    focal = width / (2 * math.tan(hfov / 2))
    # Optical x right, y down, z forward expressed in the forward/left/up mount.
    mount_from_optical = np.array([
        [0, 0, 1, 0], [-1, 0, 0, 0], [0, -1, 0, 0], [0, 0, 0, 1],
    ])
    imu_from_camera = np.linalg.solve(imu_pose.astype(float), camera_pose) @ mount_from_optical
    lines = [
        "camera_name: LeftCamera",
        "camera_model: pinhole",
        f"image_width: {width}",
        f"image_height: {height}",
        f"horizontal_fov_deg: {config['FovAngle']}",
        "# Ideal projection, square pixels, integer pixel-center convention.",
        f"intrinsics: [{focal:.10g}, {focal:.10g}, {(width-1)/2}, {(height-1)/2}]  # fx, fy, cx, cy",
        "distortion_model: none",
        f"extrinsics_timestamp_ns: {timestamp}",
        "# p_imu = T_imu_camera * p_optical (homogeneous coordinates, translation in metres).",
        "T_imu_camera:",
        *["  - [" + ", ".join(f"{v:.10g}" for v in row) + "]" for row in imu_from_camera],
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def csv_writer(stack, path, columns):
    stream = stack.enter_context(path.open("x", encoding="utf-8", newline=""))
    writer = csv.writer(stream)
    writer.writerow(columns)
    return writer


def record(directory, steps):
    scenario, camera = collection_scenario()
    for name in ("camera", "imu", "ground_truth", "metadata"):
        (directory / name).mkdir()
    metadata = directory / "metadata"
    # Keep the configuration supplied to make(), before the client fills its internal defaults.
    manifest = {
        "holoocean_version": version("holoocean"),
        "scenario": json.loads(json.dumps(scenario)),
        "steps": steps,
        "thruster_command": THRUSTERS,
        "clock": "HoloOcean state.t in simulation seconds, rounded to integer nanoseconds",
        "imu_frame": "IMUSocket, native sensor axes; specific force in m/s^2, gyro in rad/s",
        "ground_truth_frame": "T_world_imu, HoloOcean world, row-major rotation; velocity in world axes",
    }
    command = np.array(THRUSTERS, dtype=np.float32)
    frames = 0
    previous_time = -1
    rotation_columns = [f"r{i}{j}" for i in range(3) for j in range(3)]
    with ExitStack() as stack:
        images = csv_writer(stack, directory / "camera/timestamps.csv", ["timestamp_ns", "filename"])
        imu = csv_writer(stack, directory / "imu/imu.csv", [
            "timestamp_ns", "ax_m_s2", "ay_m_s2", "az_m_s2", "gx_rad_s", "gy_rad_s", "gz_rad_s",
        ])
        truth = csv_writer(stack, directory / "ground_truth/groundtruth.csv", [
            "timestamp_ns", "x_m", "y_m", "z_m", *rotation_columns, "vx_m_s", "vy_m_s", "vz_m_s",
        ])
        env = stack.enter_context(holoocean.make(scenario_cfg=scenario))
        env.reset()
        for _ in range(steps):
            state = env.step(command)
            samples = state.get(scenario["main_agent"], state)
            seconds = state["t"] if "t" in state else samples["t"]
            timestamp = round(float(seconds) * 1_000_000_000)
            if timestamp <= previous_time:
                raise ValueError(f"Non-increasing simulation timestamp: {timestamp}")
            previous_time = timestamp

            # All three sensors below are configured to deliver a fresh sample every tick.
            accel, gyro = samples["IMUSensor"][:2]
            imu.writerow([timestamp, *accel, *gyro])
            pose = samples["PoseSensor"]
            truth.writerow([timestamp, *pose[:3, 3], *pose[:3, :3].flat, *samples["VelocitySensor"]])

            if "LeftCamera" in samples:
                if frames == 0:
                    save_calibration(metadata / "camera_calibration.yaml", camera, pose,
                                     samples["LeftCameraPose"], timestamp)
                filename = f"{frames:06d}.png"
                pixels = samples["LeftCamera"]
                height, width, _ = pixels.shape
                # The Windows renderer copies Unreal FColor (BGRA bytes) into the sensor buffer.
                image = Image.frombytes("RGB", (width, height), pixels.tobytes(), "raw", "BGRX")
                image.save(directory / "camera" / filename)
                images.writerow([timestamp, filename])
                frames += 1
    if frames == 0:
        raise RuntimeError("No left camera samples received")
    manifest["sample_counts"] = {"camera": frames, "imu": steps, "ground_truth": steps}
    (metadata / "sensor_config.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=200, help="simulation ticks at 100 Hz (default: 200)")
    args = parser.parse_args()
    if args.steps < 1:
        parser.error("--steps must be positive")

    DATASETS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=DATASETS, prefix="PierHarbor_Sequence_partial_") as temp:
        # Publish only after all streams are closed. The rename stays on the same filesystem.
        sequence = Path(temp) / "sequence"
        sequence.mkdir()
        frames = record(sequence, args.steps)
        for number in count(1):
            destination = DATASETS / f"PierHarbor_Sequence_{number:03d}"
            try:
                sequence.rename(destination)
            except FileExistsError:
                continue
            print(f"{destination}\nImages: {frames}, IMU: {args.steps}, ground truth: {args.steps}")
            break


if __name__ == "__main__":
    main()
