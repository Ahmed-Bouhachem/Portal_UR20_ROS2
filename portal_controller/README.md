# Portal axes with ros2_control mock hardware

This is the first controller setup for the two sliding portal joints. It has no
UR20 arm joints, EtherCAT connection, or motor output. The default mock copies
position commands into position feedback so the controller wiring can be tested
on the laptop. An optional mode uses the mock backend from the separate
`SynapticonMotor` workspace.

## The three pieces

1. [`portal_ros2_control.xacro`](../portal_description/urdf/portal_ros2_control.xacro)
   declares the two position command and state interfaces. The default selects
   `mock_components/GenericSystem`; `synapticon_mock` selects one
   `SynapticonAxisSystem` component for each portal joint.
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

## Use the Synapticon example's mock backend

On this laptop, build the existing `SynapticonMotor` ROS package and source it
before starting the portal launch:

```bash
source /opt/ros/jazzy/setup.bash
cd /home/ghost/SynapticonMotor
colcon build --base-paths ros2 --build-base build/ros2 --install-base install/ros2 \
  --packages-select synapticon_axis_hardware
source install/ros2/setup.bash
cd /home/ghost/portal/src
colcon build --packages-select portal_description portal_controller --symlink-install
source install/setup.bash
ros2 launch portal_controller portal_mock.launch.py hardware_mode:=synapticon_mock
```

Both plugin instances use `backend=mock`. They expose position and velocity
feedback, accept the portal joint ranges (±5.5 m and ±2.85 m), and move toward
the commanded positions at up to 0.05 m/s in the simulation. The
`SynapticonMotor` source is separate from this Git repository, so the work
laptop also needs that package before this optional mode can run.

### Control only the first portal axis

For the first controller integration, run the dedicated one-axis launch after
sourcing both workspaces as above:

```bash
ros2 launch portal_controller portal_axis1.launch.py
```

This starts `axis1_trajectory_controller` for `rail_center_joint`. The
`ur20_mount_joint` stays at zero. RViz is optional: add `launch_rviz:=true` to
the command if you want to see the motion. There is no web app in this launch.

In another sourced terminal, check the controller and send a small position
goal in metres:

```bash
ros2 control list_controllers
ros2 action send_goal /axis1_trajectory_controller/follow_joint_trajectory \
  control_msgs/action/FollowJointTrajectory \
  '{trajectory: {joint_names: [rail_center_joint], points: [{positions: [0.05], time_from_start: {sec: 2}}]}}'
```

Send `0.0` to return to the start position. The Synapticon plugin is still in
`mock` mode here; this is a ROS 2 controller test with no EtherCAT connection.

The example plugin accepts exactly one joint and rejects `backend=ethercat`.
Real portal motion will require one coordinated multi-axis hardware interface
with one EtherCAT master, calibrated motor-to-metre conversion, homing, and
machine-level safety limits. The two mock instances are only for controller
and visualization testing.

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
