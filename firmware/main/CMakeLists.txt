if(EXISTS "${CMAKE_CURRENT_LIST_DIR}/../components/elias_aec/CMakeLists.txt")
    set(AEC_REQUIRES elias_aec)
    set(AEC_ENABLED 1)
else()
    set(AEC_ENABLED 0)
endif()
idf_component_register(SRCS "eyes.cpp" "body_io.cpp" "usb_audio.cpp" INCLUDE_DIRS "."
    REQUIRES board waveshare__qmi8658 espressif__usb_device_uac ${AEC_REQUIRES} esp_wifi esp_event esp_netif esp_http_server nvs_flash json esp_timer)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wno-missing-field-initializers)
set_source_files_properties(usb_audio.cpp PROPERTIES COMPILE_OPTIONS "-O2")

target_compile_definitions(${COMPONENT_LIB} PRIVATE BOOP_AEC=${AEC_ENABLED})
