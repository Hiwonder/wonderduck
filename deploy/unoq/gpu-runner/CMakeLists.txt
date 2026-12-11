cmake_minimum_required(VERSION 3.16)
project(wonderduck_object_gpu LANGUAGES CXX)

find_package(ncnn CONFIG REQUIRED)

set(WONDERDUCK_REVISION "" CACHE STRING "WonderDuck source commit used to build this runtime")
string(LENGTH "${WONDERDUCK_REVISION}" WONDERDUCK_REVISION_LENGTH)
if(NOT WONDERDUCK_REVISION_LENGTH EQUAL 40 OR NOT WONDERDUCK_REVISION MATCHES "^[0-9a-f]+$")
    message(FATAL_ERROR "Set WONDERDUCK_REVISION to the 40-character lowercase source commit")
endif()

add_executable(object-gpu-runner ../object-gpu-runner.cpp)
target_compile_features(object-gpu-runner PRIVATE cxx_std_17)
target_compile_definitions(object-gpu-runner PRIVATE WONDERDUCK_REVISION="${WONDERDUCK_REVISION}")
target_link_libraries(object-gpu-runner PRIVATE ncnn)
