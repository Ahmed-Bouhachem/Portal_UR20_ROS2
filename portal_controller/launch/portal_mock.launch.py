"""Run the two portal axes with ros2_control mock hardware, without the UR20."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import Command, FindExecutable, LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    description_share = Path(get_package_share_directory('portal_description'))
    controller_share = Path(get_package_share_directory('portal_controller'))
    robot_description = Command([
        FindExecutable(name='xacro'), ' ',
        str(description_share / 'urdf' / 'portal.urdf.xacro'),
        ' include_ur20:=false portal_mock:=true portal_hardware:=',
        LaunchConfiguration('hardware_mode'),
    ])

    return LaunchDescription([
        DeclareLaunchArgument('launch_rviz', default_value='true'),
        DeclareLaunchArgument('hardware_mode', default_value='generic_mock',
                              choices=['generic_mock', 'synapticon_mock']),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            output='screen',
            parameters=[{'robot_description': robot_description}],
        ),
        Node(
            package='controller_manager',
            executable='ros2_control_node',
            output='screen',
            parameters=[str(controller_share / 'config' / 'portal_controller.yaml'),
                        {'robot_description': robot_description}],
        ),
        Node(
            package='controller_manager',
            executable='spawner',
            arguments=['joint_state_broadcaster'],
            output='screen',
        ),
        Node(
            package='controller_manager',
            executable='spawner',
            arguments=['portal_joint_trajectory_controller'],
            output='screen',
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            arguments=['-d', str(description_share / 'rviz' / 'portal.rviz')],
            condition=IfCondition(LaunchConfiguration('launch_rviz')),
            output='screen',
        ),
    ])
