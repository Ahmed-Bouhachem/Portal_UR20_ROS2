cmake_minimum_required(VERSION 3.8)
project(portal_description)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(moveit_core REQUIRED)
find_package(srdfdom REQUIRED)
find_package(urdf REQUIRED)

add_executable(collision_guard src/collision_guard.cpp)
ament_target_dependencies(collision_guard
  rclcpp sensor_msgs moveit_core srdfdom urdf
)
target_compile_features(collision_guard PUBLIC cxx_std_17)

install(TARGETS collision_guard
  DESTINATION lib/${PROJECT_NAME}
)

install(PROGRAMS scripts/degree_joint_slider.py
  DESTINATION lib/${PROJECT_NAME}
)

install(DIRECTORY launch meshes rviz urdf simulator
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
