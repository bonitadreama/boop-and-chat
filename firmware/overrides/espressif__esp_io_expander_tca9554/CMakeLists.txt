# Modified for the Boop & Chat ESP32-S3 build. See THIRD-PARTY.md.
# Boop & Chat build: manifest dependencies made explicit for offline build.
set(req)
if("${IDF_VERSION_MAJOR}.${IDF_VERSION_MINOR}" VERSION_GREATER_EQUAL "5.2.6")
    list(APPEND req "esp_driver_i2c")
else()
    list(APPEND req "driver")
endif()

idf_component_register(SRCS "esp_io_expander_tca9554.c" INCLUDE_DIRS "include" REQUIRES espressif__esp_io_expander ${req})
