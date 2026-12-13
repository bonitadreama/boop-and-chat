# Modified for the Boop & Chat ESP32-S3 build. See THIRD-PARTY.md.
# Boop & Chat build: manifest dependencies made explicit for offline build.
set(REQ "driver" "esp_lcd")

# espressif__esp_lcd_touch is declared in idf_component.yml, which is only acted upon by the
# component manager. Add it explicitly when the component manager is disabled.
idf_build_get_property(idf_component_manager IDF_COMPONENT_MANAGER)
if(NOT idf_component_manager)
    list(APPEND REQ espressif__esp_lcd_touch)
endif()

idf_component_register(SRCS "esp_lcd_touch_cst816s.c" INCLUDE_DIRS "include" REQUIRES espressif__esp_lcd_touch ${REQ})
