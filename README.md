# Portal: RViz and web preview

For ongoing work across the private and work laptops, follow
[GITHUB_SYNC.md](GITHUB_SYNC.md). The archive in
[COPY_TO_WORK_LAPTOP.md](COPY_TO_WORK_LAPTOP.md) is a one-time transfer option.

For the new **portal-only ros2_control mock**, see
[portal_controller/README.md](portal_controller/README.md). It starts RViz with
two sliding joints and no UR20 arm or web app.

This workspace currently runs a **simulation preview** of the portal and UR20.
The browser sliders request joint positions; the collision guard publishes the
accepted positions to RViz and back to the browser. No motor or UR20 hardware is
connected by this launch.

## Start both viewers

From a terminal on the ROS 2 Jazzy laptop:

```bash
cd /home/ghost/portal/src
source /opt/ros/jazzy/setup.bash
colcon build --packages-select portal_description --symlink-install
source install/setup.bash
ros2 launch portal_description web_simulator.launch.py
```

Flask is installed in this laptop's user Python packages. On another Ubuntu
installation, install it once with
`python3 -m pip install --user --break-system-packages -r portal_description/simulator/requirements.txt`.
No virtual environment activation is needed.

RViz opens on the desktop. Open <http://127.0.0.1:5000> for the web app. Stop
the launch with `Ctrl+C` in its terminal. If port 5000 is busy, add
`port:=5001` to the launch command and open that port instead.

## What is running

- `robot_state_publisher` turns accepted joint positions into link transforms.
- `collision_guard` checks model limits and collisions before publishing
  `/joint_states`.
- The Flask app sends slider targets on `/joint_states_requested` and reads
  accepted positions from `/joint_states`.
- RViz and the browser display the accepted pose.

The `portal_controller` package now has a separate two-axis mock launch; it is
**not** started by this web preview. The UR20 is present in this preview model,
but real UR20 and portal motor control are future integration steps.

After changing `portal_description/urdf/portal.urdf.xacro`, regenerate the plain
URDF read by the browser and restart the launch:

```bash
xacro portal_description/urdf/portal.urdf.xacro -o portal_description/urdf/portal.urdf
```

For simulator API details, see [the simulator README](portal_description/simulator/README.md).
