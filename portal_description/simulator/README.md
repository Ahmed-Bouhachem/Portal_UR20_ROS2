# Portal URDF simulator

A local Flask app that renders the generated portal URDF in a browser and moves
its two sliding joints and six UR20 joints. It reads STL meshes from the ROS
installation (including the UR20 collision meshes) and bundles Three.js, so the
browser does not need a CDN. The RViz launch routes slider requests through the
existing collision guard and draws the accepted joint state in both viewers.
This is a kinematic preview; it never connects to ctrlX or sends hardware
commands.

## Run with RViz

From the workspace directory (`/home/ghost/portal/src`):

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch portal_description web_simulator.launch.py
```

Flask is installed in the laptop's user Python packages. For a fresh Ubuntu
installation, run
`python3 -m pip install --user --break-system-packages -r portal_description/simulator/requirements.txt`
once before launching. No virtual environment is required.

Open <http://127.0.0.1:5000>. The launch starts robot_state_publisher,
collision_guard, the Flask browser interface, and RViz. It does not start the
separate Qt slider window, which would compete for the same joints. To use a
different port, pass `port:=5001`. For a headless ROS test, pass
`launch_rviz:=false`.

For a browser-only preview, run `python3 portal_description/simulator/app.py`
instead of the launch command. In that mode, only joint limits are applied;
collision avoidance is not active. The UR20 meshes must be available in the
installed `ur_description` package. If its share directory is somewhere else,
set `UR_DESCRIPTION_SHARE` to that directory before starting the app.

After editing `portal.urdf.xacro`, regenerate the URDF before restarting:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
xacro portal_description/urdf/portal.urdf.xacro -o portal_description/urdf/portal.urdf
```

## API

- `GET /api/model` returns the URDF, joint types, limits, and current positions.
- `GET /api/state` returns accepted positions and requested targets in metres
  and radians.
- `POST /api/state` accepts `{"positions": {"rail_center_joint": 1.0}}`. In
  RViz mode this publishes the target to `/joint_states_requested`; the
  collision guard publishes accepted positions on `/joint_states`.
- `POST /api/reset` restores the starting pose.

The API is simulation-only. A future ctrlX adapter can read measured positions
from the Data Layer and publish them to the same viewer, with explicit separate
simulation and live modes. The RViz collision guard is a sampled preview check,
not a physical safety controller.
