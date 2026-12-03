from pathlib import Path
from math import pi

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.substitutions import Command, FindExecutable
from launch_ros.actions import Node


def generate_launch_description():
    share_dir = Path(get_package_share_directory('portal_description'))
    xacro_file = share_dir / 'urdf' / 'portal.urdf.xacro'
    rviz_file = share_dir / 'rviz' / 'portal.rviz'

    robot_description = Command([FindExecutable(name='xacro'), ' ', str(xacro_file)])

    return LaunchDescription([
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            parameters=[{'robot_description': robot_description}],
        ),
        Node(
            package='portal_description',
            executable='collision_guard',
            name='collision_guard',
            output='screen',
            parameters=[{'robot_description': robot_description}],
        ),
        Node(
            package='portal_description',
            executable='degree_joint_slider.py',
            name='degree_joint_slider',
            output='screen',
            parameters=[{'zeros.ur20_shoulder_lift_joint': -pi / 2}],
            # The guard checks requests before robot_state_publisher sees them.
            remappings=[('/joint_states', '/joint_states_requested')],
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            arguments=['-d', str(rviz_file)],
        ),
    ])
