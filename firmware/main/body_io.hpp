// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include <cstdint>
#include <cstddef>
namespace body {
struct Status { bool imu=false, armed=false, speaker=false, usb_ready=false, usb_streaming=false, usb_muted=false; float accel_g=0, gyro_dps=0; unsigned pickups=0, read_errors=0, audio_packets=0, audio_errors=0, usb_packets=0, usb_dropped_bytes=0, usb_host_volume=0, usb_volume_limit=0, usb_effective_volume=0, usb_pcm_peak=0, usb_pcm_peak_max=0, usb_pcm_clipped=0, usb_gap_us=0, usb_max_step=0, usb_pending=0; };
struct MotionBoot { int attempts=0, error_a=-1, error_b=-1, address=0; };
MotionBoot motion_boot();
using Callback=void (*)(const char *kind,const char *id,float value);
void start(Callback callback);
Status status();
bool bell(const char *id,int volume=65);
bool audio_start(const char *session);
bool audio_push(const char *session,const int16_t *samples,int count);
bool audio_stop(const char *session);
int64_t last_pickup_ms();
bool usb_receive(const int16_t *samples, size_t count);
void usb_volume(unsigned volume);
void usb_volume_limit(unsigned volume);
void usb_mute(bool muted);
}
