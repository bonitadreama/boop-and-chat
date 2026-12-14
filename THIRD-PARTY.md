# Licensing and credits

The original hardware firmware, Windows installer, bridge, gallery and build helpers in this source tree are licensed under [GNU GPL version 3 only](LICENSE). The original [practice code](practice/LICENSE) and its copy in windows/studio.py are MIT. Retain copyright, license and modification notices. Third-party material remains under its own terms.

GPLv3 allows paid distribution. People who distribute covered modified software must keep the covered work under GPLv3 and follow the license's source requirements when shipping binaries. See sections 4–6, including installation information where applicable. This doesn't require private changes to be submitted here. These software licenses don't imply project endorsement of a seller.

## Included upstream material

* **USB speaker queue.** The [USB audio driver override](firmware/overrides/espressif__usb_device_uac/usb_device_uac.c) modifies Espressif's driver to queue playback blocks and count lost or stale audio. It retains the [upstream license](firmware/overrides/espressif__usb_device_uac/LICENSE).

The board support package comes from [Waveshare-ESP32-components at 30d0ac3](https://github.com/waveshareteam/Waveshare-ESP32-components/tree/30d0ac3b8b6b27ebd402c5852819cbe0dab92749/bsp/esp32_s3_touch_amoled_1_8). Our starting point was a locally modified checkout of [OpenAI's board preparation script at ab9a8c9](https://github.com/openai/openai-live-esp32/blob/ab9a8c9f7c8059b7ef4ca82d7691466465139b90/tools/prepare_voice.py). The prepared panel source and display header carry OpenAI's modification notices. Our changes include explicit CMake dependencies and enabling both directions on the audio codec. See the [upstream notice](licenses/openai-live-esp32-NOTICE.txt) for context. Its references to the Live SDK, transport and fonts describe the upstream project. Those packages are not part of our copied board directory.

* **firmware/components/board** — Waveshare ESP32-S3-Touch-AMOLED-1.8 BSP v2.0.3, based on the board support used in OpenAI's [openai-live-esp32](https://github.com/openai/openai-live-esp32). [Apache-2.0](firmware/components/board/LICENSE). Boop & Chat makes build requirements explicit for local component resolution. The upstream board README describes other variants which this installer does not support.
* **firmware/overrides** — modified build files for Espressif components and [LVGL](https://github.com/lvgl/lvgl), plus USB audio configuration and descriptor changes for duplex sound. See each component's LICENSE and individual source headers, including [TinyUSB](https://github.com/hathach/tinyusb) notices. These files adapt component discovery, dependencies and the audio interface to this build.
* The [ESP-SR license text](licenses/ESP-SR.txt) is included for review. The optional libraries are not in this source tree.

## Inputs obtained separately

* [ESP-IDF](https://github.com/espressif/esp-idf), [Waveshare's QMI8658 driver](https://github.com/waveshareteam/Waveshare-ESP32-components/tree/master/sensor/qmi8658), display, touch, audio and other registry software are listed in [the component pins](firmware/registry.json) or provided with the SDK. Inspect their licenses and binary components before redistribution. The optional ESP-SR path has Espressif-product restrictions. Do not assume GPL compatibility.
* [Python](https://www.python.org/), Tcl/Tk, [esptool](https://github.com/espressif/esptool), [pySerial](https://github.com/pyserial/pyserial), [Pillow](https://github.com/python-pillow/Pillow), [PyInstaller](https://pyinstaller.org/) and their dependencies are separate inputs. See [Windows requirements](windows/requirements.txt).
* [OpenAI tunnel-client](https://github.com/openai/tunnel-client) is downloaded separately. The Windows build stages pinned programs and notices locally. Check redistribution rights before distributing any bundled client.

This is a source release candidate. A successful personal build is not a clearance to distribute its generated binaries. Review all linked and bundled components, corresponding source, installation information and required notices before publishing binaries.
