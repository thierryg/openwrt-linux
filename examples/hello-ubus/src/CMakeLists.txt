cmake_minimum_required(VERSION 3.13)
project(hello-ubus C)

add_compile_options(-Wall -Wextra -Werror -std=gnu11)

find_library(UBOX_LIBRARY ubox REQUIRED)
find_library(UBUS_LIBRARY ubus REQUIRED)
find_library(BLOBMSG_JSON_LIBRARY blobmsg_json REQUIRED)
find_path(UBOX_INCLUDE_DIR libubox/uloop.h REQUIRED)

add_executable(hello-ubus main.c)
target_include_directories(hello-ubus PRIVATE ${UBOX_INCLUDE_DIR})
target_link_libraries(hello-ubus
	${UBUS_LIBRARY} ${BLOBMSG_JSON_LIBRARY} ${UBOX_LIBRARY})

install(TARGETS hello-ubus RUNTIME DESTINATION sbin)
