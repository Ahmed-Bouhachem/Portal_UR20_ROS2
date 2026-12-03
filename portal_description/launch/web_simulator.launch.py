"""Flask sliders -> collision guard -> joint states -> RViz and browser model."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.conditions import IfCondition
from launch.substitutions import Command, FindExecutable, LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share_dir = Path(get_package_share_directory('portal_description'))
    robot_description = Command([
        FindExecutable(name='xacro'), ' ', str(share_dir / 'urdf' / 'portal.urdf.xacro')
    ])

    return LaunchDescription([
        DeclareLaunchArgument('port', default_value='5000'),
        DeclareLaunchArgument('launch_rviz', default_value='true'),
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
        ExecuteProcess(
            cmd=[FindExecutable(name='python3'), str(share_dir / 'simulator' / 'app.py'),
                 '--ros', '--port', LaunchConfiguration('port')],
            output='screen',
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            arguments=['-d', str(share_dir / 'rviz' / 'portal.rviz')],
            condition=IfCondition(LaunchConfiguration('launch_rviz')),
        ),
    ])
