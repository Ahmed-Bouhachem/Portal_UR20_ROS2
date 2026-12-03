# Keep the portal workspace in sync with GitHub

The source is published at
<https://github.com/Ahmed-Bouhachem/Portal_UR20_ROS2>. This repository is
public. It contains the portal meshes and code; `build/`, `install/`, `log/`,
editor state, and the one-time transfer archive are excluded by `.gitignore`.

## Git on this laptop

This workspace has an empty, read-only `.git` directory reserved by the local
environment. Use `./portal-git` here; it runs normal Git with local history in
`.portal_git/`. A clone on the work laptop uses ordinary `git` commands.

The repository is already connected on this laptop through SSH, and the first
upload is complete. Use `./portal-git` for the commands below.

## First clone on the work laptop

```bash
mkdir -p ~/portal_ws/src
git clone git@github.com:Ahmed-Bouhachem/Portal_UR20_ROS2.git ~/portal_ws/src/portal_project
cd ~/portal_ws
source /opt/ros/jazzy/setup.bash
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
colcon build --symlink-install
source install/setup.bash
ros2 launch portal_controller portal_mock.launch.py
```

Before cloning through SSH, add the work laptop's SSH public key to your
GitHub account and check the connection with `ssh -T git@github.com`. An HTTPS
clone also works for reading this public repository, but pushing changes from
that laptop still requires GitHub authentication.

This launch controls mock joints only. The current Git repository does not
contain a Synapticon hardware driver or a motor-ready launch.

## After each change

On this laptop, pull before editing, then commit and push source edits:

```bash
cd /home/ghost/portal/src
./portal-git pull --ff-only
./portal-git add -A
./portal-git status
./portal-git commit -m "Describe the change"
./portal-git push
```

On the work laptop, stop the running launch before updating it, then pull and
build:

```bash
git -C ~/portal_ws/src/portal_project pull --ff-only
cd ~/portal_ws
colcon build --symlink-install
source install/setup.bash
```

For changes made on the work laptop, commit and push there first. Pull on this
laptop before starting another edit. Git will report conflicts if both laptops
change the same lines; resolve those before running the updated project.
