# Portal axes with ros2_control mock hardware

This is the first controller setup for the two sliding portal joints. It has no
UR20 arm joints, EtherCAT connection, or motor output. The mock hardware copies
position commands into position feedback so the controller wiring can be tested
on the laptop.

## The three pieces

1. [`portal_ros2_control.xacro`](../portal_description/urdf/portal_ros2_control.xacro)
   declares the two position command and state interfaces and selects
   `mock_components/GenericSystem`.
2. [`portal_controller.yaml`](config/portal_controller.yaml) configures the
   controller manager, joint state broadcaster, and trajectory controller.
3. [`portal_mock.launch.py`](launch/portal_mock.launch.py) starts those nodes,
   robot state publisher, and RViz. It expands the main Xacro with
   `include_ur20:=false portal_mock:=true`.

The file extension is **`.xacro`**, not `.xarco`.

## Run

From `/home/ghost/portal/src`:

```bash
source /opt/ros/jazzy/setup.bash
colcon build --packages-select portal_description portal_controller --symlink-install
source install/setup.bash
ros2 launch portal_controller portal_mock.launch.py
```

To check the active controllers in another terminal, source the same setup files
and run `ros2 control list_controllers` and `ros2 topic echo --once /joint_states`.

Send a small test goal (metres), then change both positions back to `0.0`:

```bash
ros2 action send_goal /portal_joint_trajectory_controller/follow_joint_trajectory \
  control_msgs/action/FollowJointTrajectory \
  '{trajectory: {joint_names: [rail_center_joint, ur20_mount_joint], points: [{positions: [0.1, 0.0], time_from_start: {sec: 2}}]}}'
```

This launch is separate from `web_simulator.launch.py`. Run one launch at a time:
the web preview uses `collision_guard` as its `/joint_states` publisher, while
this launch uses `joint_state_broadcaster`. The mock mirrors commands without
physical dynamics or collision protection. Hardware integration will require a
Synapticon-compatible EtherCAT hardware interface, real feedback, homing, and
independent physical safety limits.
