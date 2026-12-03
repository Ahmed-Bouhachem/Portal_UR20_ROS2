# Copy this portal workspace to the work laptop

The source archive contains `portal_description`, `portal_controller`, and the
project READMEs. It does not contain this laptop's `build/`, `install/`, `log/`,
Python caches, or hidden machine configuration.

## Copy and extract

Copy `portal-workspace-source-2026-12-03.tar.gz` to the work laptop using a USB
drive or an approved transfer method. On the work laptop, create a standard ROS
workspace and extract the archive into its `src` directory:

```bash
mkdir -p ~/portal_ws/src
tar -xzf ~/Downloads/portal-workspace-source-2026-12-03.tar.gz -C ~/portal_ws/src
cd ~/portal_ws
```

Change `~/Downloads/` if you saved the archive elsewhere. The work laptop needs
Ubuntu 24.04, ROS 2 Jazzy, `colcon`, and `rosdep`. Install the source package
dependencies and build locally:

```bash
source /opt/ros/jazzy/setup.bash
rosdep update
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
colcon build --symlink-install
source install/setup.bash
```

If `rosdep` reports that it has not been initialized, run `sudo rosdep init`
once, then repeat `rosdep update`.

## Check the copy before connecting motors

Run the two-axis mock in RViz:

```bash
ros2 launch portal_controller portal_mock.launch.py
```

For the separate web and RViz preview, install the Flask version in
`src/portal_description/simulator/requirements.txt` and launch:

```bash
python3 -m pip install --user --break-system-packages -r src/portal_description/simulator/requirements.txt
ros2 launch portal_description web_simulator.launch.py
```

Open <http://127.0.0.1:5000> on the work laptop. Run one launch at a time.
Both launches are simulations. The archive contains no Synapticon EtherCAT
driver or motor-ready hardware launch.

When making later edits, copy a new source archive or use an approved Git
repository. Rebuild on the work laptop after source changes; do not copy this
laptop's `build/` or `install/` directories.
