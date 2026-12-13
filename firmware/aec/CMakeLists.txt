idf_component_register(INCLUDE_DIRS "include" REQUIRES espressif__dl_fft esp_timer)
add_prebuilt_library(elias_audio_processor "${CMAKE_CURRENT_LIST_DIR}/lib/libesp_audio_processor.a" PRIV_REQUIRES ${COMPONENT_NAME})
add_prebuilt_library(elias_dl_support "${CMAKE_CURRENT_LIST_DIR}/lib/libdl_lib.a" PRIV_REQUIRES ${COMPONENT_NAME})
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--start-group" elias_audio_processor elias_dl_support "-Wl,--end-group")
