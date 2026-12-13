# Modified for the Boop & Chat ESP32-S3 build. See THIRD-PARTY.md.
# Boop & Chat build: manifest dependencies made explicit for offline build.
idf_component_register(
    SRCS
        "esp_lcd_panel_io_3wire_spi.c"
    INCLUDE_DIRS
        "include"
    PRIV_REQUIRES
        "driver"
    REQUIRES
        espressif__esp_io_expander espressif__cmake_utilities
        "esp_lcd")

include(package_manager)
cu_pkg_define_version(${CMAKE_CURRENT_LIST_DIR})
