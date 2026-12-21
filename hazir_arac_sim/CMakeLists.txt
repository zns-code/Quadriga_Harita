cmake_minimum_required(VERSION 3.0.2)
project(hazir_arac_sim)

find_package(catkin REQUIRED COMPONENTS
  rospy
  std_msgs
  gazebo_ros
  gazebo_msgs
)

catkin_package()

catkin_install_python(PROGRAMS
  scripts/generate_world.py
  scripts/make_sign_textures.py
  scripts/traffic_lights_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)
