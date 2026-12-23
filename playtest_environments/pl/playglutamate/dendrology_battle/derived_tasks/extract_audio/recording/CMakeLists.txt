cmake_minimum_required(VERSION 3.16...3.31)
project(record C)

set(MGBA_SOURCE "" CACHE PATH "A checkout of mGBA")
set(CMAKE_POLICY_VERSION_MINIMUM 3.5) # mGBA asks for a version that new CMakes have dropped
set(LIBMGBA_ONLY ON)
set(M_CORE_GB OFF)
add_subdirectory(${MGBA_SOURCE} mgba EXCLUDE_FROM_ALL)

add_executable(record record.c)
# The library's own build flags change the layout of its structs.
get_target_property(MGBA_DEFINITIONS mgba COMPILE_DEFINITIONS)
target_compile_definitions(record PRIVATE ${MGBA_DEFINITIONS})
target_include_directories(record PRIVATE ${MGBA_SOURCE}/include)
target_compile_options(record PRIVATE -Wall -Wextra)
target_link_libraries(record PRIVATE mgba)
set_target_properties(record PROPERTIES C_STANDARD 11)
