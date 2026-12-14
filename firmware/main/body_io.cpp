// SPDX-License-Identifier: GPL-3.0-only
#include <cmath>
#include <cstdio>
#include <cstring>
#include <algorithm>
#include <memory>
#include "body_io.hpp"
#include "usb_audio.hpp"
#include "bsp/esp-bsp.h"
#include "esp_codec_dev.h"
#include "esp_timer.h"
#include "qmi8658.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "freertos/stream_buffer.h"

namespace body {
static portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;
static Status state;
static Callback emit=nullptr;
static int64_t picked_at=0;
static QueueHandle_t sound_queue;
struct Sound {char id[40];int volume; bool pcm=false; unsigned generation=0; int count=0; int16_t samples[2400];};
static char audio_session[33]{};
static unsigned audio_generation=0;
static int64_t audio_contact=0;
static StreamBufferHandle_t usb_buffer;
static int64_t usb_contact=0;
// USB hosts may attenuate PCM without sending a hardware volume request.
// Start at unity, as the original Live firmware did, and let host PCM control it.
static unsigned usb_level=100;
static unsigned usb_limit=100;
static bool usb_muted=false;
static int64_t now(){return esp_timer_get_time()/1000;}
Status status(){portENTER_CRITICAL(&mux);auto copy=state;copy.usb_streaming=usb_contact && now()-usb_contact<200;copy.usb_host_volume=usb_level;copy.usb_volume_limit=usb_limit;copy.usb_effective_volume=std::min(usb_level,usb_limit);copy.usb_muted=usb_muted;portEXIT_CRITICAL(&mux);return copy;}
void usb_volume(unsigned volume){portENTER_CRITICAL(&mux);usb_level=std::min(volume,100u);portEXIT_CRITICAL(&mux);}
void usb_volume_limit(unsigned volume){portENTER_CRITICAL(&mux);usb_limit=std::min(volume,100u);portEXIT_CRITICAL(&mux);}
void usb_mute(bool muted){portENTER_CRITICAL(&mux);usb_muted=muted;portEXIT_CRITICAL(&mux);}
bool usb_receive(const int16_t *samples,size_t count){
    if(!usb_buffer || !count)return false;
    unsigned peak=0,clipped=0;
    for(size_t i=0;i<count;++i){unsigned value=samples[i]<0?-int(samples[i]):samples[i];peak=std::max(peak,value);if(value>=32767)++clipped;}
    portENTER_CRITICAL(&mux);
    state.usb_pcm_peak=peak;state.usb_pcm_peak_max=std::max(state.usb_pcm_peak_max,peak);state.usb_pcm_clipped+=clipped;
    usb_contact=now();
    if(audio_session[0]){audio_session[0]=0;++audio_generation;}
    portEXIT_CRITICAL(&mux);
    size_t bytes=count*sizeof(int16_t);
    // One USB producer and one codec consumer; never block the USB task.
    size_t sent=xStreamBufferSpacesAvailable(usb_buffer)>=bytes ? xStreamBufferSend(usb_buffer,samples,bytes,0):0;
    if(sent!=bytes){portENTER_CRITICAL(&mux);state.usb_dropped_bytes+=bytes-sent;portEXIT_CRITICAL(&mux);}
    return sent==bytes;
}
int64_t last_pickup_ms(){portENTER_CRITICAL(&mux);auto value=picked_at;portEXIT_CRITICAL(&mux);return value;}
bool bell(const char *id,int volume){
    if(!status().speaker || status().usb_streaming || !sound_queue || volume<0 || volume>70)return false;
    portENTER_CRITICAL(&mux);bool streaming=audio_session[0];portEXIT_CRITICAL(&mux);
    if(streaming)return false;
    auto sound=std::make_unique<Sound>();snprintf(sound->id,sizeof(sound->id),"%s",id);sound->volume=volume;
    return xQueueSend(sound_queue,sound.get(),0)==pdTRUE;
}
bool audio_start(const char *session){
    if(!status().speaker || status().usb_streaming || !sound_queue)return false;
    xQueueReset(sound_queue);
    portENTER_CRITICAL(&mux);++audio_generation;snprintf(audio_session,sizeof(audio_session),"%s",session);audio_contact=now();portEXIT_CRITICAL(&mux);
    return true;
}
bool audio_stop(const char *session){
    portENTER_CRITICAL(&mux);
    bool match=!strcmp(session,audio_session);
    if(match){audio_session[0]=0;++audio_generation;}
    portEXIT_CRITICAL(&mux);
    if(match)xQueueReset(sound_queue);
    return match;
}
bool audio_push(const char *session,const int16_t *samples,int count){
    if(count<1 || count>2400)return false;
    Sound packet{};packet.pcm=true;packet.volume=55;packet.count=count;
    portENTER_CRITICAL(&mux);
    bool match=audio_session[0] && !strcmp(session,audio_session) && now()-audio_contact<2000;
    packet.generation=audio_generation;
    if(match)audio_contact=now();
    portEXIT_CRITICAL(&mux);
    if(!match)return false;
    memcpy(packet.samples,samples,count*sizeof(int16_t));
    return xQueueSend(sound_queue,&packet,0)==pdTRUE;
}
static MotionBoot boot;
MotionBoot motion_boot(){
    portENTER_CRITICAL(&mux);auto result=boot;portEXIT_CRITICAL(&mux);
    return result;
}
static void motion_task(void*){
    // The display, touch and audio codecs share this bus. Give startup time
    // to settle without delaying USB or resetting the shared bus.
    qmi8658_dev_t imu{};
    MotionBoot report;
    bool cleanup_failed=false;
    for(int delay:{350,300,600,1000,1500,2500}){
        vTaskDelay(pdMS_TO_TICKS(delay));
        ++report.attempts;
        auto bus=bsp_i2c_get_handle();
        for(uint8_t address:{uint8_t(0x6a),uint8_t(0x6b)}){
            esp_err_t err=bus?i2c_master_probe(bus,address,100):ESP_ERR_INVALID_STATE;
            if(err==ESP_OK)err=qmi8658_init(&imu,bus,address);
            if(err==ESP_OK)err=qmi8658_set_accel_odr(&imu,QMI8658_ACCEL_ODR_62_5HZ);
            if(err==ESP_OK)err=qmi8658_set_gyro_odr(&imu,QMI8658_GYRO_ODR_62_5HZ);
            (address==0x6a?report.error_a:report.error_b)=err;
            if(err==ESP_OK){report.address=address;break;}
            // The driver retains the handle even if identity or setup fails.
            if(imu.dev_handle && i2c_master_bus_rm_device(imu.dev_handle)!=ESP_OK){
                cleanup_failed=true;break;
            }
            imu={};
        }
        portENTER_CRITICAL(&mux);boot=report;portEXIT_CRITICAL(&mux);
        if(report.address || cleanup_failed)break;
    }
    if(!report.address){emit("IMU_FAILED","",0);vTaskDelete(nullptr);return;}
    portENTER_CRITICAL(&mux);state.imu=true;portEXIT_CRITICAL(&mux);
    float bx=0,by=0,bz=0,px=0,py=0,pz=0;bool first=true,armed=false;
    int quiet=0,evidence=0;int64_t cooldown=0;
    for(;;){
        qmi8658_data_t data{};
        if(qmi8658_read_sensor_data(&imu,&data)!=ESP_OK){
            portENTER_CRITICAL(&mux);++state.read_errors;state.armed=false;portEXIT_CRITICAL(&mux);
            quiet=0;armed=false;vTaskDelay(pdMS_TO_TICKS(200));continue;
        }
        float x=data.accelX/1000.f,y=data.accelY/1000.f,z=data.accelZ/1000.f;
        float g=std::sqrt(x*x+y*y+z*z);
        float spin=std::sqrt(data.gyroX*data.gyroX+data.gyroY*data.gyroY+data.gyroZ*data.gyroZ);
        if(first){bx=px=x;by=py=y;bz=pz=z;first=false;}
        float step=std::sqrt((x-px)*(x-px)+(y-py)*(y-py)+(z-pz)*(z-pz));
        float delta=std::sqrt((x-bx)*(x-bx)+(y-by)*(y-by)+(z-bz)*(z-bz));
        px=x;py=y;pz=z;
        // This board reports about 6-7 dps at rest; allow that bias to rearm.
        bool still=step<.035f && spin<12.f && g>.8f && g<1.2f;
        if(!armed){
            quiet=still ? quiet+1:0;
            bx=x;by=y;bz=z;
            if(quiet>=30 && now()>=cooldown){armed=true;evidence=0;}
        }else{
            bool moved=delta>.16f || (delta>.07f && spin>25.f);
            evidence=moved ? evidence+1:0;
            if(evidence>=2){
                armed=false;quiet=0;cooldown=now()+3000;
                portENTER_CRITICAL(&mux);picked_at=now();++state.pickups;portEXIT_CRITICAL(&mux);
                emit("PICKUP","",delta);
            }else if(still && delta<.06f){bx=.98f*bx+.02f*x;by=.98f*by+.02f*y;bz=.98f*bz+.02f*z;}
        }
        portENTER_CRITICAL(&mux);state.armed=armed;state.accel_g=g;state.gyro_dps=spin;portEXIT_CRITICAL(&mux);
        vTaskDelay(pdMS_TO_TICKS(50));
    }
}
static void sound_task(void*){
    auto speaker=bsp_audio_codec_speaker_init();
    esp_codec_dev_sample_info_t format{};format.sample_rate=24000;format.channel=1;format.bits_per_sample=16;
    if(!speaker || esp_codec_dev_open(speaker,&format)!=ESP_CODEC_DEV_OK){emit("AUDIO_FAILED","",0);vTaskDelete(nullptr);return;}
    esp_codec_dev_set_out_vol(speaker,65);esp_codec_dev_set_out_mute(speaker,true);
    if(esp_codec_dev_set_in_gain(speaker,12.0f)!=ESP_CODEC_DEV_OK){emit("MIC_FAILED","",0);vTaskDelete(nullptr);return;}
    portENTER_CRITICAL(&mux);state.speaker=true;portEXIT_CRITICAL(&mux);
    bool usb_ok=start_usb_audio(speaker);
    portENTER_CRITICAL(&mux);state.usb_ready=usb_ok;portEXIT_CRITICAL(&mux);
    Sound request{};int16_t samples[480];
    int applied_usb_level=-1;bool applied_usb_mute=true;
    bool primed=false;
    int64_t last_write=0;
    int previous=0;
    for(;;){
        // Start with three 10 ms blocks. Drain short sounds after input pauses.
        const auto available=xStreamBufferBytesAvailable(usb_buffer);
        portENTER_CRITICAL(&mux);
        const auto age=now()-usb_contact;
        portEXIT_CRITICAL(&mux);
        if(available>=1440 || (available>=480 && age>=12))primed=true;
        if(primed && available>=480){
            auto count=xStreamBufferReceive(usb_buffer,samples,480,0);
            portENTER_CRITICAL(&mux);bool fresh=now()-usb_contact<200;auto level=std::min(usb_level,usb_limit);bool muted=usb_muted;portEXIT_CRITICAL(&mux);
            if(fresh){
                if(applied_usb_level!=int(level))esp_codec_dev_set_out_vol(speaker,level);
                if(applied_usb_level<0 || applied_usb_mute!=muted)esp_codec_dev_set_out_mute(speaker,muted);
                applied_usb_level=level;applied_usb_mute=muted;
                unsigned step=0;
                for(size_t i=0;i<count/sizeof(int16_t);++i){
                    if(last_write || i)step=std::max(step,unsigned(std::abs(int(samples[i])-previous)));
                    previous=samples[i];
                }
                usb_audio_reference(samples,count/sizeof(int16_t),muted || level==0);
                bool ok=esp_codec_dev_write(speaker,samples,count)==ESP_CODEC_DEV_OK;
                const auto stamp=esp_timer_get_time();
                portENTER_CRITICAL(&mux);
                if(ok)++state.usb_packets;else ++state.audio_errors;
                if(last_write){
                    state.usb_gap_us=std::max(state.usb_gap_us,unsigned(stamp-last_write));
                    state.usb_max_step=std::max(state.usb_max_step,step);
                }else{
                    state.usb_gap_us=0;
                    state.usb_max_step=step;
                }
                state.usb_pending=available;
                portEXIT_CRITICAL(&mux);
                last_write=stamp;
            }
            continue;
        }
        if(status().usb_streaming){vTaskDelay(pdMS_TO_TICKS(1));continue;}
        primed=false;last_write=0;
        applied_usb_level=-1;
        // Discard a final partial USB block once the stream expires.
        xStreamBufferReceive(usb_buffer,samples,sizeof(samples),0);
        if(xQueueReceive(sound_queue,&request,pdMS_TO_TICKS(5))!=pdTRUE){
            esp_codec_dev_set_out_mute(speaker,true);
            portENTER_CRITICAL(&mux);
            if(audio_session[0] && now()-audio_contact>=2000){audio_session[0]=0;++audio_generation;}
            portEXIT_CRITICAL(&mux);
            continue;
        }
        if(status().usb_streaming)continue;
        if(request.pcm){
            portENTER_CRITICAL(&mux);bool valid=audio_session[0] && request.generation==audio_generation;portEXIT_CRITICAL(&mux);
            if(valid){
                esp_codec_dev_set_out_vol(speaker,55);esp_codec_dev_set_out_mute(speaker,false);
                bool written=esp_codec_dev_write(speaker,request.samples,request.count*sizeof(int16_t))==ESP_CODEC_DEV_OK;
                portENTER_CRITICAL(&mux);if(written)++state.audio_packets;else ++state.audio_errors;portEXIT_CRITICAL(&mux);
                if(!written){
                    esp_codec_dev_set_out_mute(speaker,true);emit("AUDIO_FAILED","",0);
                }
            }
            continue;
        }
        bool ok=esp_codec_dev_set_out_vol(speaker,request.volume)==ESP_CODEC_DEV_OK
            && esp_codec_dev_set_out_mute(speaker,false)==ESP_CODEC_DEV_OK;
        emit("SOUND_STARTED",request.id,request.volume);
        for(int offset=0;ok && offset<18000;offset+=480){
            if(status().usb_streaming){ok=false;break;}
            int count=std::min(480,18000-offset);
            for(int i=0;i<count;++i){
                float t=(offset+i)/24000.f;
                auto note=[](float age,float hz){
                    if(age<0)return 0.f;
                    float attack=std::min(1.f,age/.008f);
                    return attack*std::exp(-age*7.f)*(std::sin(6.2831853f*hz*age)+.24f*std::sin(6.2831853f*hz*2.76f*age));
                };
                float tone=note(t,1046.5f)+.75f*note(t-.12f,1318.5f);
                float fade=std::clamp((.75f-t)/.04f,0.f,1.f);
                samples[i]=int16_t(std::clamp(tone*fade*10000.f,-28000.f,28000.f));
            }
            ok=esp_codec_dev_write(speaker,samples,count*sizeof(int16_t))==ESP_CODEC_DEV_OK;
        }
        memset(samples,0,sizeof(samples));esp_codec_dev_write(speaker,samples,sizeof(samples));
        vTaskDelay(pdMS_TO_TICKS(100));esp_codec_dev_set_out_mute(speaker,true);
        emit(ok ? "SOUND_ACK":"SOUND_FAILED",request.id,request.volume);
    }
}
void start(Callback callback){
    emit=callback;sound_queue=xQueueCreate(4,sizeof(Sound));
    usb_buffer=xStreamBufferCreate(3840,1);
    configASSERT(usb_buffer);
    xTaskCreate(motion_task,"elias_motion",4096,nullptr,3,nullptr);
    xTaskCreatePinnedToCore(sound_task,"elias_bell",12288,nullptr,7,nullptr,0);
}
}
