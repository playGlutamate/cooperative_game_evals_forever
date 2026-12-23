# gba_host.mjs and gba_host.wasm: ../environment/emulator/gba_host.c with only the Game Boy Advance half of mGBA linked
# in, for a browser. build.sh fetches mGBA and runs this. Its twin for computers is ../environment/emulator/CMakeLists.txt.
cmake_minimum_required(VERSION 3.16...3.31)
project(gba_host_browser C)

set(MGBA_SOURCE "" CACHE PATH "A checkout of mGBA")
set(MGBA_COMMIT "" CACHE STRING "The commit it is at")
set(HOST ${CMAKE_CURRENT_SOURCE_DIR}/../environment/emulator)

set(CMAKE_POLICY_VERSION_MINIMUM 3.5) # mGBA asks for a version that new CMakes have dropped
set(LIBMGBA_ONLY ON)
set(M_CORE_GB OFF)
# No threads: a page may only use them when its server sends special headers, and GitHub Pages cannot.
add_compile_definitions(_GNU_SOURCE DISABLE_THREADING)
# mGBA looks for these, and with Emscripten the search finds functions that are not there.
foreach(name PTHREAD PTHREAD_CREATE STRLCPY POPCOUNT32 SNPRINTF_L CRC32)
	set(HAVE_${name} OFF CACHE INTERNAL "")
endforeach()
add_subdirectory(${MGBA_SOURCE} mgba EXCLUDE_FROM_ALL)

# Everything that gba_host.h offers.
file(STRINGS ${HOST}/gba_host.h offered REGEX "^GBA_API .*\\(")
list(TRANSFORM offered REPLACE "^GBA_API .*[ *](gba_[a-z_]+)\\(.*" "_\\1")
list(JOIN offered "," offered)

add_executable(gba_host ${HOST}/gba_host.c)
set_target_properties(gba_host PROPERTIES SUFFIX .mjs C_STANDARD 11)
# The library's own build flags change the layout of its structs, so the shim must see the same ones.
get_target_property(MGBA_DEFINITIONS mgba COMPILE_DEFINITIONS)
target_compile_definitions(gba_host PRIVATE ${MGBA_DEFINITIONS} MGBA_COMMIT="${MGBA_COMMIT}")
target_include_directories(gba_host PRIVATE ${MGBA_SOURCE}/include)
target_compile_options(gba_host PRIVATE -Wall -Wextra)
target_link_libraries(gba_host PRIVATE mgba)
target_link_options(gba_host PRIVATE -O3 -sMODULARIZE=1 -sEXPORT_ES6=1 -sENVIRONMENT=web,worker -sFILESYSTEM=0
	-sALLOW_MEMORY_GROWTH=1 -sEXPORTED_FUNCTIONS=${offered},_malloc,_free -sEXPORTED_RUNTIME_METHODS=HEAPU8)
