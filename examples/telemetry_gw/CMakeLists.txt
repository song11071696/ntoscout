cmake_minimum_required(VERSION 3.16)
project(telemetry_gw C)
add_executable(gw gw.c)
install(TARGETS gw)
