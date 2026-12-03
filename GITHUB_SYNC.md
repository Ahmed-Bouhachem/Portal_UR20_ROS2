# Keep the portal workspace in sync with GitHub

Use a private repository approved for this project. The source includes the
portal meshes and code; `build/`, `install/`, `log/`, editor state, and the
one-time transfer archive are excluded by `.gitignore`.

## First push from this laptop

This workspace has an empty, read-only `.git` directory reserved by the local
environment. Use `./portal-git` here; it runs normal Git with local history in
`.portal_git/`. A clone on the work laptop uses ordinary `git` commands.

After creating an empty private GitHub repository, replace `<REPOSITORY_URL>`
with its HTTPS or SSH clone URL:

```bash
cd /home/ghost/portal/src
./portal-git remote add origin <REPOSITORY_URL>
./portal-git push -u origin main
```

## First clone on the work laptop

```bash
mkdir -p ~/portal_ws/src
git clone <REPOSITORY_URL> ~/portal_ws/src/portal_project
cd ~/portal_ws
source /opt/ros/jazzy/setup.bash
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
colcon build --symlink-install
source install/setup.bash
ros2 launch portal_controller portal_mock.launch.py
```

This launch controls mock joints only. The current Git repository does not
contain a Synapticon hardware driver or a motor-ready launch.

## After each change

On this laptop, commit and push source edits:

```bash
cd /home/ghost/portal/src
./portal-git add portal_description portal_controller README.md GITHUB_SYNC.md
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
