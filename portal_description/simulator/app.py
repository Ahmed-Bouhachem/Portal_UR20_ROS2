#!/usr/bin/env python3
"""Portal browser preview; optionally mirror the RViz collision-guard state."""

import argparse
import math
import os
from pathlib import Path
import threading
import time
import xml.etree.ElementTree as ET

from flask import Flask, abort, jsonify, request, send_from_directory
from werkzeug.serving import WSGIRequestHandler


PACKAGE_DIR = Path(__file__).resolve().parents[1]
URDF_FILE = PACKAGE_DIR / "urdf" / "portal.urdf"
UR_DESCRIPTION_DIR = Path(
    os.environ.get("UR_DESCRIPTION_SHARE", "/opt/ros/jazzy/share/ur_description")
)


def load_model():
    urdf = URDF_FILE.read_text(encoding="utf-8")
    robot = ET.fromstring(urdf)
    joints = {}
    positions = {}
    for joint in robot.findall("joint"):
        kind = joint.get("type")
        if kind not in ("prismatic", "revolute", "continuous"):
            continue
        name = joint.get("name")
        limit = joint.find("limit")
        lower = float(limit.get("lower")) if limit is not None and limit.get("lower") else -math.pi
        upper = float(limit.get("upper")) if limit is not None and limit.get("upper") else math.pi
        initial = -math.pi / 2 if name == "ur20_shoulder_lift_joint" else 0.0
        joints[name] = {"type": kind, "lower": lower, "upper": upper}
        positions[name] = initial
    return urdf, joints, positions


URDF, JOINTS, HOME = load_model()
positions = HOME.copy()
targets = HOME.copy()
state_lock = threading.Lock()
bridge = None
app = Flask(__name__, static_folder="static", static_url_path="/static")
app.json.sort_keys = False


class QuietRequestHandler(WSGIRequestHandler):
    """Keep the startup URL visible without logging every polling request."""

    def log_request(self, code="-", size="-"):
        pass


class RosBridge:
    """Send requested poses to the guard and read only its accepted poses."""

    def __init__(self):
        import rclpy
        from rclpy.signals import SignalHandlerOptions
        from sensor_msgs.msg import JointState

        self.rclpy = rclpy
        self.JointState = JointState
        # Let Flask's main thread handle Ctrl+C, then shut ROS down in close().
        rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
        self.node = rclpy.create_node("portal_web_simulator")
        self.last_state_time = 0.0
        self.publisher = self.node.create_publisher(JointState, "/joint_states_requested", 10)
        self.subscriber = self.node.create_subscription(
            JointState, "/joint_states", self.receive_state, 10
        )
        # Repeat targets so a request sent during ROS discovery is not lost.
        self.timer = self.node.create_timer(0.2, self.publish_targets)
        self.thread = threading.Thread(target=self.spin, daemon=True)
        self.thread.start()

    def spin(self):
        from rclpy.executors import ExternalShutdownException

        try:
            self.rclpy.spin(self.node)
        except ExternalShutdownException:
            # ROS can receive Ctrl+C before Flask finishes its shutdown.
            pass

    def receive_state(self, message):
        with state_lock:
            for name, value in zip(message.name, message.position):
                if name in JOINTS and math.isfinite(value):
                    positions[name] = value
            self.last_state_time = time.monotonic()

    def publish_targets(self):
        with state_lock:
            requested = targets.copy()
        message = self.JointState()
        message.header.stamp = self.node.get_clock().now().to_msg()
        message.name = list(requested)
        message.position = list(requested.values())
        self.publisher.publish(message)

    def close(self):
        try:
            self.rclpy.try_shutdown()
            self.thread.join(timeout=2)
            self.node.destroy_node()
        except KeyboardInterrupt:
            # A terminal Ctrl+C can reach us again as launch forwards SIGINT.
            pass


def state_data():
    with state_lock:
        current = positions.copy()
        requested = targets.copy()
    return {
        "positions": current,
        "targets": requested,
        "mode": "rviz" if bridge is not None else "simulation",
        "connected": bridge is not None and time.monotonic() - bridge.last_state_time < 2,
    }


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/model")
def model():
    return jsonify({"urdf": URDF, "joints": JOINTS, "home": HOME, **state_data()})


@app.get("/api/state")
def get_state():
    return jsonify(state_data())


@app.post("/api/state")
def set_state():
    payload = request.get_json(silent=True)
    updates = payload.get("positions") if isinstance(payload, dict) else None
    if not isinstance(updates, dict) or not updates:
        return jsonify({"error": "Send a nonempty positions object."}), 400
    checked = {}
    for name, value in updates.items():
        if name not in JOINTS:
            return jsonify({"error": f"Unknown joint: {name}"}), 400
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return jsonify({"error": f"Invalid position for {name}"}), 400
        joint = JOINTS[name]
        if value < joint["lower"] or value > joint["upper"]:
            return jsonify({"error": f"{name} must be between {joint['lower']} and {joint['upper']}"}), 400
        checked[name] = float(value)
    with state_lock:
        targets.update(checked)
        if bridge is None:
            positions.update(checked)
    return jsonify(state_data())


@app.post("/api/reset")
def reset_state():
    with state_lock:
        targets.update(HOME)
        if bridge is None:
            positions.update(HOME)
    return jsonify(state_data())


@app.get("/assets/<package>/<path:filename>")
def asset(package, filename):
    if not filename.startswith("meshes/") or Path(filename).suffix.lower() not in {".stl", ".dae", ".png", ".jpg", ".jpeg"}:
        abort(404)
    roots = {
        "portal_description": PACKAGE_DIR,
        "ur_description": UR_DESCRIPTION_DIR,
    }
    root = roots.get(package)
    if root is None:
        abort(404)
    return send_from_directory(root, filename)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--ros", action="store_true", help="Link to /joint_states_requested and /joint_states")
    args = parser.parse_args()
    if args.ros:
        bridge = RosBridge()
    try:
        app.run(host=args.host, port=args.port, debug=False, use_reloader=False,
                request_handler=QuietRequestHandler)
    except KeyboardInterrupt:
        pass
    finally:
        if bridge is not None:
            bridge.close()
