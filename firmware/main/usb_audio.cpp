// SPDX-License-Identifier: GPL-3.0-only
// USB full duplex: stereo 48k playback and mono 48k capture, codec mono 24k.
// Audio is transient; no recordings, model, or generated speech.
#include <cstring>
#include "usb_device_uac.h"
#include "usb_audio.hpp"
#include "body_io.hpp"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include <algorithm>
#include <cmath>
#if BOOP_AEC
#include "esp_aec.h"
#endif
#include "esp_heap_caps.h"
#include "audio_resampler.hpp"

static esp_codec_dev_handle_t mic_codec;
struct MicBlock { int16_t pcm[480]; int64_t time; };
struct ReferenceBlock { int16_t pcm[240]; };
static QueueHandle_t mic_queue;
static QueueHandle_t reference_queue;
#if BOOP_AEC
static aec_handle_t *aec=nullptr;
#endif
static portMUX_TYPE mic_mux=portMUX_INITIALIZER_UNLOCKED;
static UsbMicStatus mic_state;
static int64_t mic_contact=0;
static int64_t test_mute_until=0;
static unsigned requested_gain=12;
void usb_mic_gain(unsigned db){portENTER_CRITICAL(&mic_mux);requested_gain=std::min(db,24u);portEXIT_CRITICAL(&mic_mux);}
void usb_aec_enable(bool enabled){portENTER_CRITICAL(&mic_mux);mic_state.aec_enabled=enabled;mic_state.aec_max_us=0;portEXIT_CRITICAL(&mic_mux);}
void usb_audio_reference(const int16_t *samples,size_t count,bool muted){
    if(!reference_queue || count!=240)return;
    ReferenceBlock block{},discard{};
    if(!muted)memcpy(block.pcm,samples,sizeof(block.pcm));
    if(xQueueSend(reference_queue,&block,0)!=pdTRUE){
        xQueueReceive(reference_queue,&discard,0);xQueueSend(reference_queue,&block,0);
        portENTER_CRITICAL(&mic_mux);++mic_state.reference_drops;portEXIT_CRITICAL(&mic_mux);
    }
}
void usb_mic_test_mute(unsigned duration_ms){
    portENTER_CRITICAL(&mic_mux);test_mute_until=esp_timer_get_time()+int64_t(std::min(duration_ms,30000u))*1000;portEXIT_CRITICAL(&mic_mux);
}
UsbMicStatus usb_mic_status(){
    portENTER_CRITICAL(&mic_mux);auto result=mic_state;
    result.streaming=mic_contact && esp_timer_get_time()-mic_contact<200000;
    result.test_mute_remaining_ms=std::max<int64_t>(0,test_mute_until-esp_timer_get_time())/1000;
    portEXIT_CRITICAL(&mic_mux);return result;
}
static void capture(void*) {
    MicBlock block{},discard{};
    ReferenceBlock ref{};
    Audio24to16 mic_filter,ref_filter;
    int16_t raw[240],near16[160],far16[160];
    alignas(16) static int16_t near_frame[512],far_frame[512],clean_frame[512];
    unsigned frame_used=0,output_used=0,applied_gain=12;
    int16_t previous=0;
    auto rms=[](const int16_t *pcm){float sum=0;for(int i=0;i<512;++i)sum+=float(pcm[i])*pcm[i];return unsigned(std::sqrt(sum/512));};
    for(;;){
        portENTER_CRITICAL(&mic_mux);unsigned gain=requested_gain;portEXIT_CRITICAL(&mic_mux);
        if(gain!=applied_gain){
            if(esp_codec_dev_set_in_gain(mic_codec,float(gain))==ESP_CODEC_DEV_OK){applied_gain=gain;portENTER_CRITICAL(&mic_mux);mic_state.gain_db=gain;portEXIT_CRITICAL(&mic_mux);}
            else {portENTER_CRITICAL(&mic_mux);++mic_state.errors;portEXIT_CRITICAL(&mic_mux);}
        }
        bool ok=esp_codec_dev_read(mic_codec,raw,sizeof(raw))==ESP_CODEC_DEV_OK;
        if(!ok){
            portENTER_CRITICAL(&mic_mux);++mic_state.errors;portEXIT_CRITICAL(&mic_mux);
            vTaskDelay(pdMS_TO_TICKS(10));continue;
        }
        unsigned peak=0,clipped=0;for(auto sample:raw){unsigned value=sample<0?-int(sample):sample;peak=std::max(peak,value);if(value>=32767)++clipped;}
        portENTER_CRITICAL(&mic_mux);mic_state.peak=peak;mic_state.clipped+=clipped;portEXIT_CRITICAL(&mic_mux);
        if(xQueueReceive(reference_queue,&ref,0)!=pdTRUE)memset(ref.pcm,0,sizeof(ref.pcm));
        mic_filter.convert(raw,near16);ref_filter.convert(ref.pcm,far16);
        for(unsigned i=0;i<160;++i){
            near_frame[frame_used]=near16[i];far_frame[frame_used++]=far16[i];
            if(frame_used!=512)continue;
            frame_used=0;int64_t start=esp_timer_get_time();
            portENTER_CRITICAL(&mic_mux);bool enabled=mic_state.aec_enabled;portEXIT_CRITICAL(&mic_mux);
#if BOOP_AEC
            if(aec && enabled)aec_process(aec,near_frame,far_frame,clean_frame);
            else
#endif
                memcpy(clean_frame,near_frame,sizeof(clean_frame));
            unsigned elapsed=esp_timer_get_time()-start;
            auto raw_rms=rms(near_frame),clean_rms=rms(clean_frame),ref_rms=rms(far_frame);
            portENTER_CRITICAL(&mic_mux);
            ++mic_state.aec_frames;mic_state.aec_max_us=std::max(mic_state.aec_max_us,elapsed);
            mic_state.aec_raw_rms=raw_rms;mic_state.aec_clean_rms=clean_rms;mic_state.aec_ref_rms=ref_rms;
            portEXIT_CRITICAL(&mic_mux);
            const int16_t *selected=enabled ? clean_frame:near_frame;
            // Interpolate 16k microphone output to host 48k; playback stays 24k.
            for(unsigned n=0;n<512;++n){
                int current=selected[n],delta=current-int(previous);
                for(int up=1;up<=3;++up){
                    block.pcm[output_used++]=int16_t(int(previous)+delta*up/3);
                    if(output_used!=480)continue;
                    output_used=0;block.time=esp_timer_get_time();
                    if(xQueueSend(mic_queue,&block,0)!=pdTRUE){
                        xQueueReceive(mic_queue,&discard,0);xQueueSend(mic_queue,&block,0);
                        portENTER_CRITICAL(&mic_mux);++mic_state.dropped;portEXIT_CRITICAL(&mic_mux);
                    }
                }
                previous=selected[n];
            }
        }
    }
}
static esp_err_t input(uint8_t *data,size_t len,size_t *read,void*){
    *read=0;
    // Configuration fixes host capture to 10ms, mono PCM48k/16bit.
    if(len!=960)return ESP_ERR_INVALID_SIZE;
    memset(data,0,len);MicBlock block{};bool found=false;
    static bool primed=false;static int64_t last_input=0;
    int64_t current=esp_timer_get_time();
    if(current-last_input>200000){
        while(xQueueReceive(mic_queue,&block,0)==pdTRUE){}
        primed=false;
    }
    last_input=current;
    if(!primed && uxQueueMessagesWaiting(mic_queue)>=4)primed=true;
    if(primed)while(xQueueReceive(mic_queue,&block,0)==pdTRUE){
        if(current-block.time<120000){found=true;break;}
    }
    if(found)memcpy(data,block.pcm,len);
    *read=len;
    portENTER_CRITICAL(&mic_mux);mic_contact=esp_timer_get_time();
    bool test_muted=mic_contact<test_mute_until;
    ++mic_state.blocks;if(!found){if(primed)++mic_state.underruns;else ++mic_state.startup_blocks;}portEXIT_CRITICAL(&mic_mux);
    if(test_muted)memset(data,0,len);
    return ESP_OK;
}

static esp_err_t output(uint8_t *data, size_t len, void*) {
    // USB feedback can produce an odd number of stereo frames in a packet.
    // Preserve partial pairs across callbacks instead of dropping those packets.
    static uint8_t pending[8];
    static size_t pending_bytes=0;
    static int64_t last_data=0;
    int64_t current=esp_timer_get_time();
    if(current-last_data>200000)pending_bytes=0;
    last_data=current;
    int16_t mono[240];
    size_t used = 0;
    for (size_t offset = 0; offset < len; ++offset) {
        pending[pending_bytes++]=data[offset];
        if(pending_bytes!=sizeof(pending))continue;
        int16_t pair[4];
        memcpy(pair, pending, sizeof(pair));
        pending_bytes=0;
        // Average channels and consecutive frames. Bounded, no allocation.
        mono[used++] = (int32_t(pair[0]) + pair[1] + pair[2] + pair[3]) / 4;
        if (used == 240) {
            body::usb_receive(mono, used);
            used = 0;
        }
    }
    if (used) body::usb_receive(mono, used);
    return ESP_OK;
}
static void volume(uint32_t value, void*) { body::usb_volume(value); }
static void mute(uint32_t value, void*) { body::usb_mute(value != 0); }
bool start_usb_audio(esp_codec_dev_handle_t codec) {
    mic_codec=codec;
    // Verify voice-band gain and anti-alias rejection on the actual target.
    if(!audio_resampler_self_test())return false;
    mic_queue=xQueueCreate(8,sizeof(MicBlock));
    reference_queue=xQueueCreate(12,sizeof(ReferenceBlock));
    if(!mic_queue || !reference_queue)return false;
#if BOOP_AEC
    aec_config_t ac{};ac.mic_num=1;ac.ref_num=1;ac.out_num=1;ac.filter_length=4;ac.sample_rate=16000;
    ac.caps=MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT;ac.mode=AEC_MODE_FD_LOW_COST;ac.nlp_level=AEC_NLP_LEVEL_NORMAL;
    aec=aec_create_from_config(&ac);
    if(aec && aec_get_chunksize(aec)!=512){aec_destroy(aec);aec=nullptr;}
    portENTER_CRITICAL(&mic_mux);mic_state.aec_ready=aec!=nullptr;portEXIT_CRITICAL(&mic_mux);
#else
    usb_aec_enable(false);
#endif
    // Keep DSP on core 1 above display work (priority 4), below speaker (7)
    // and USB callbacks (8). Blocking codec reads leave time for the display.
    if(xTaskCreatePinnedToCore(capture,"elias_usb_mic",12288,nullptr,6,nullptr,1)!=pdPASS){
        vQueueDelete(mic_queue);mic_queue=nullptr;return false;
    }
    portENTER_CRITICAL(&mic_mux);mic_state.ready=true;portEXIT_CRITICAL(&mic_mux);
    uac_device_config_t config{};
    config.output_cb = output;
    config.input_cb = input;
    config.set_volume_cb = volume;
    config.set_mute_cb = mute;
    return uac_device_init(&config) == ESP_OK;
}
