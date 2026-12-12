cmake_minimum_required(VERSION 3.5)
project(h0_house_world)

find_package(ament_cmake REQUIRED)

install(DIRECTORY
  worlds
  launch
  DESTINATION share/${PROJECT_NAME}
)

ament_package()

