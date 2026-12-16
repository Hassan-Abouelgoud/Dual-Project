cmake_minimum_required(VERSION 3.8)
project(coop_sim)

find_package(ament_cmake REQUIRED)

# Stage 0 probe files live in probe/ and are run straight from the source tree;
# they are not installed. The final world (Stage 1) goes in worlds/ and models/.
install(DIRECTORY worlds models launch config
  DESTINATION share/${PROJECT_NAME})

ament_environment_hooks("${CMAKE_CURRENT_SOURCE_DIR}/hooks/${PROJECT_NAME}.dsv.in")

ament_package()
