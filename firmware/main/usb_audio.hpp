// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "esp_codec_dev.h"
bool start_usb_audio(esp_codec_dev_handle_t codec);
struct UsbMicStatus { bool ready=false, streaming=false, aec_ready=false, aec_enabled=true; unsigned blocks=0, errors=0, underruns=0, dropped=0, peak=0, clipped=0, test_mute_remaining_ms=0, gain_db=12, startup_blocks=0, aec_frames=0, aec_max_us=0, aec_raw_rms=0, aec_clean_rms=0, aec_ref_rms=0, reference_drops=0; };
UsbMicStatus usb_mic_status();
void usb_mic_test_mute(unsigned duration_ms);
void usb_mic_gain(unsigned db);
void usb_aec_enable(bool enabled);
void usb_audio_reference(const int16_t *samples,size_t count,bool muted);
