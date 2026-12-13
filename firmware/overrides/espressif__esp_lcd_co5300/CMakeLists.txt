# Modified for the Boop & Chat ESP32-S3 build. See THIRD-PARTY.md.
# Boop & Chat build: manifest dependencies made explicit for offline build.
idf_component_register(SRCS "esp_lcd_co5300.c" "esp_lcd_co5300_spi.c" "esp_lcd_co5300_mipi.c"
                       INCLUDE_DIRS "include"
                       PRIV_INCLUDE_DIRS "priv_include"
                       REQUIRES espressif__cmake_utilities "esp_lcd" "driver")

include(package_manager)
cu_pkg_define_version(${CMAKE_CURRENT_LIST_DIR})
