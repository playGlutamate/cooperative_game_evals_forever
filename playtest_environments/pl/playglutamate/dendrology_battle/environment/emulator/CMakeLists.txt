# libgba_host: gba_host.c with only the Game Boy Advance half of mGBA linked in. build.sh fetches mGBA and runs this.
cmake_minimum_required(VERSION 3.16...3.31)
project(gba_host C)

set(MGBA_SOURCE "" CACHE PATH "A checkout of mGBA")
set(MGBA_COMMIT "" CACHE STRING "The commit it is at")

set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_C_VISIBILITY_PRESET hidden)
set(CMAKE_POLICY_VERSION_MINIMUM 3.5) # mGBA asks for a version that new CMakes have dropped
set(LIBMGBA_ONLY ON)
set(M_CORE_GB OFF)
add_subdirectory(${MGBA_SOURCE} mgba EXCLUDE_FROM_ALL)

add_library(gba_host SHARED gba_host.c)
# The library's own build flags change the layout of its structs, so the shim must see the same ones.
get_target_property(MGBA_DEFINITIONS mgba COMPILE_DEFINITIONS)
target_compile_definitions(gba_host PRIVATE ${MGBA_DEFINITIONS} MGBA_COMMIT="${MGBA_COMMIT}")
target_include_directories(gba_host PRIVATE ${MGBA_SOURCE}/include)
target_compile_options(gba_host PRIVATE -Wall -Wextra)
target_link_libraries(gba_host PRIVATE mgba)
set_target_properties(gba_host PROPERTIES C_STANDARD 11)
if(NOT APPLE)
	target_link_options(gba_host PRIVATE -Wl,--exclude-libs,ALL -Wl,--no-undefined)
endif()
