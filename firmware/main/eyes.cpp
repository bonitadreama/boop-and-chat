// SPDX-License-Identifier: GPL-3.0-only
// Boop & Chat peripheral firmware. USB audio peripheral; no model or cloud client.
#include <cstdio>
#include <cstring>
#include <algorithm>
#include "bsp/esp-bsp.h"
#include "bsp/display.h"
#include "esp_event.h"
#include "esp_http_server.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_random.h"
#include "esp_timer.h"
extern "C" uint32_t boop_spk_lost(void);
extern "C" uint32_t boop_spk_stale(void);
#include "esp_wifi.h"
#include "nvs_flash.h"
#include "cJSON.h"
// Patched locally in a separate image. No secrets in the template.
struct Setup {char marker[16],ssid[33],password[65],token[65];};
static const volatile Setup settings={"BCSETUP2026V2!!","","",""};
static char pairing_key[65];
static bool offline=true;

static const char* test_id="local-first-wink";
#include "expressions.hpp"
#include "body_io.hpp"
#include "usb_audio.hpp"

struct Event { unsigned seq; char kind[20]; char command[40]; char expression[20]; int x, y; float value; };
struct Command {
    char id[40]{}; char expression[20]="tink";
    int duration=900, gaze_x=0, gaze_y=0, side=-1;
    int64_t deadline=0;
    bool sound_only=false; int volume=65;
};
static Event history[32]{};
static unsigned sequence = 0;
static SemaphoreHandle_t history_mutex;
static QueueHandle_t commands;
static char boot_id[20], mac[20], ip_text[32] = "Joining Wi-Fi...";
static Command recent_commands[16]{};
static unsigned recent_index = 0;
static portMUX_TYPE state_lock = portMUX_INITIALIZER_UNLOCKED;
static int64_t last_contact = 0;
static lv_obj_t *caption, *footer, *address;
static Command active{};
static int64_t active_start=0, active_end=0;
static char reported_face[20]="waiting";
static int reported_remaining=0;
static bool reported_touch=false;
static face::Paint paint;

static int64_t ms() { return esp_timer_get_time() / 1000; }
static void add_event(const char *kind, const char *command = "", int x = -1, int y = -1, const char *expression = "", float value=0) {
    xSemaphoreTake(history_mutex, portMAX_DELAY);
    Event &e = history[sequence % 32];
    e = {}; e.seq = ++sequence; e.x = x; e.y = y;
    e.value=value;
    snprintf(e.kind, sizeof(e.kind), "%s", kind);
    snprintf(e.command, sizeof(e.command), "%s", command);
    snprintf(e.expression, sizeof(e.expression), "%s", expression);
    const auto logged_seq=e.seq;
    xSemaphoreGive(history_mutex);
    printf("ELIAS_EVENT %u %s %s %d %d\n", logged_seq, kind, command, x, y);
}
static void body_event(const char *kind,const char *id,float value){add_event(kind,id,-1,-1,"",value);}

static bool authorized(httpd_req_t *r) {
    char value[100]{};
    if (httpd_req_get_hdr_value_str(r, "Authorization", value, sizeof(value)) != ESP_OK) return false;
    char expected[72]{};
    if(offline || strlen(pairing_key)!=64)return false;
    snprintf(expected,sizeof expected,"Bearer %s",pairing_key);
    unsigned diff = strlen(value) ^ (sizeof(expected) - 1);
    for (size_t i = 0; i < sizeof(expected) - 1; ++i) diff |= value[i] ^ expected[i];
    return diff == 0;
}
static esp_err_t respond(httpd_req_t *r, cJSON *j) {
    char *body = cJSON_PrintUnformatted(j);
    httpd_resp_set_type(r, "application/json");
    httpd_resp_set_hdr(r, "Cache-Control", "no-store");
    esp_err_t result = httpd_resp_send(r, body, HTTPD_RESP_USE_STRLEN);
    cJSON_free(body); cJSON_Delete(j); return result;
}
static esp_err_t unavailable(httpd_req_t *r, const char *message) {
    httpd_resp_set_status(r, "503 Service Unavailable");
    return httpd_resp_send(r, message, HTTPD_RESP_USE_STRLEN);
}
static esp_err_t state_handler(httpd_req_t *r) {
    if (!authorized(r)) return httpd_resp_send_err(r, HTTPD_401_UNAUTHORIZED, "Unauthorized");
    portENTER_CRITICAL(&state_lock); last_contact = ms(); portEXIT_CRITICAL(&state_lock);
    Event snapshot[32]; unsigned count, latest;
    xSemaphoreTake(history_mutex, portMAX_DELAY);
    latest = sequence; count = std::min(sequence, 32u);
    for (unsigned i = 0; i < count; ++i) snapshot[i] = history[(latest - count + i) % 32];
    xSemaphoreGive(history_mutex);
    auto *j = cJSON_CreateObject();
    cJSON_AddStringToObject(j, "device", "elias-eyes");
    cJSON_AddStringToObject(j, "mac", mac);
    cJSON_AddStringToObject(j, "boot_id", boot_id);
    cJSON_AddNumberToObject(j, "protocol_version", 3);
    cJSON_AddStringToObject(j, "reaction_policy", "explicit_commands_only");
    const auto sensors=body::status();
    auto *hardware=cJSON_AddObjectToObject(j,"body");
    cJSON_AddBoolToObject(hardware,"imu_ready",sensors.imu);
    const auto motion=body::motion_boot();
    cJSON_AddNumberToObject(hardware,"imu_start_attempts",motion.attempts);
    cJSON_AddNumberToObject(hardware,"imu_address",motion.address);
    cJSON_AddNumberToObject(hardware,"imu_error_a",motion.error_a);
    cJSON_AddNumberToObject(hardware,"imu_error_b",motion.error_b);
    cJSON_AddBoolToObject(hardware,"pickup_armed",sensors.armed);
    cJSON_AddBoolToObject(hardware,"speaker_ready",sensors.speaker);
    cJSON_AddNumberToObject(hardware,"audio_packets_written",sensors.audio_packets);
    cJSON_AddNumberToObject(hardware,"audio_write_errors",sensors.audio_errors);
    cJSON_AddBoolToObject(hardware,"usb_audio_ready",sensors.usb_ready);
    cJSON_AddBoolToObject(hardware,"usb_audio_streaming",sensors.usb_streaming);
    cJSON_AddNumberToObject(hardware,"usb_audio_packets_written",sensors.usb_packets);
    cJSON_AddNumberToObject(hardware,"usb_audio_dropped_bytes",sensors.usb_dropped_bytes);
    cJSON_AddNumberToObject(hardware,"usb_rx_lost_bytes",boop_spk_lost());
    cJSON_AddNumberToObject(hardware,"usb_gap_us",sensors.usb_gap_us);
    cJSON_AddNumberToObject(hardware,"usb_max_step",sensors.usb_max_step);
    cJSON_AddNumberToObject(hardware,"usb_pending",sensors.usb_pending);
    cJSON_AddNumberToObject(hardware,"usb_rx_stale_bytes",boop_spk_stale());
    cJSON_AddNumberToObject(hardware,"usb_host_volume",sensors.usb_host_volume);
    cJSON_AddNumberToObject(hardware,"usb_volume_limit",sensors.usb_volume_limit);
    cJSON_AddNumberToObject(hardware,"usb_effective_volume",sensors.usb_effective_volume);
    cJSON_AddBoolToObject(hardware,"usb_speaker_muted",sensors.usb_muted);
    cJSON_AddNumberToObject(hardware,"usb_pcm_peak",sensors.usb_pcm_peak);
    cJSON_AddNumberToObject(hardware,"usb_pcm_peak_max",sensors.usb_pcm_peak_max);
    cJSON_AddNumberToObject(hardware,"usb_pcm_clipped_samples",sensors.usb_pcm_clipped);
    const auto mic=usb_mic_status();
    cJSON_AddBoolToObject(hardware,"usb_mic_ready",mic.ready);
    cJSON_AddBoolToObject(hardware,"usb_mic_streaming",mic.streaming);
    cJSON_AddNumberToObject(hardware,"usb_mic_blocks",mic.blocks);
    cJSON_AddNumberToObject(hardware,"usb_mic_read_errors",mic.errors);
    cJSON_AddNumberToObject(hardware,"usb_mic_underruns",mic.underruns);
    cJSON_AddNumberToObject(hardware,"usb_mic_discarded_blocks",mic.dropped);
    cJSON_AddNumberToObject(hardware,"usb_mic_peak",mic.peak);
    cJSON_AddNumberToObject(hardware,"usb_mic_clipped_samples",mic.clipped);
    cJSON_AddNumberToObject(hardware,"usb_mic_test_mute_remaining_ms",mic.test_mute_remaining_ms);
    cJSON_AddNumberToObject(hardware,"usb_mic_gain_db",mic.gain_db);
    cJSON_AddBoolToObject(hardware,"aec_ready",mic.aec_ready);
    cJSON_AddBoolToObject(hardware,"aec_enabled",mic.aec_enabled);
    cJSON_AddNumberToObject(hardware,"aec_frames",mic.aec_frames);
    cJSON_AddNumberToObject(hardware,"aec_max_process_us",mic.aec_max_us);
    cJSON_AddNumberToObject(hardware,"aec_raw_rms",mic.aec_raw_rms);
    cJSON_AddNumberToObject(hardware,"aec_clean_rms",mic.aec_clean_rms);
    cJSON_AddNumberToObject(hardware,"aec_reference_rms",mic.aec_ref_rms);
    cJSON_AddNumberToObject(hardware,"aec_reference_drops",mic.reference_drops);
    cJSON_AddNumberToObject(hardware,"usb_mic_startup_blocks",mic.startup_blocks);
    cJSON_AddNumberToObject(hardware,"acceleration_g",sensors.accel_g);
    cJSON_AddNumberToObject(hardware,"rotation_dps",sensors.gyro_dps);
    cJSON_AddNumberToObject(hardware,"pickup_count",sensors.pickups);
    cJSON_AddNumberToObject(hardware,"imu_read_errors",sensors.read_errors);
    char displayed[20]; int remaining; bool touched;
    portENTER_CRITICAL(&state_lock);
    memcpy(displayed,reported_face,sizeof(displayed));remaining=reported_remaining;touched=reported_touch;
    portEXIT_CRITICAL(&state_lock);
    cJSON_AddStringToObject(j,"expression",displayed);
    cJSON_AddNumberToObject(j,"remaining_ms",remaining);
    cJSON_AddBoolToObject(j,"touch_reaction",touched);
    auto *supported=cJSON_AddArrayToObject(j,"expressions");
    for(auto name:face::names)cJSON_AddItemToArray(supported,cJSON_CreateString(name));
    cJSON_AddNumberToObject(j, "latest_seq", latest);
    cJSON_AddNumberToObject(j, "oldest_seq", count ? snapshot[0].seq : 0);
    auto *arr = cJSON_AddArrayToObject(j, "events");
    for (unsigned i = 0; i < count; ++i) {
        auto *e = cJSON_CreateObject();
        cJSON_AddNumberToObject(e, "seq", snapshot[i].seq);
        cJSON_AddStringToObject(e, "kind", snapshot[i].kind);
        cJSON_AddStringToObject(e, "command_id", snapshot[i].command);
        cJSON_AddStringToObject(e, "expression", snapshot[i].expression);
        cJSON_AddNumberToObject(e, "x", snapshot[i].x);
        cJSON_AddNumberToObject(e, "y", snapshot[i].y);
        if(!strcmp(snapshot[i].kind,"PICKUP")){
            cJSON_AddBoolToObject(e,"inferred",true);
            cJSON_AddNumberToObject(e,"motion_delta_g",snapshot[i].value);
        }
        cJSON_AddItemToArray(arr, e);
    }
    return respond(r, j);
}
static esp_err_t tink_handler(httpd_req_t *r) {
    if (!authorized(r)) return httpd_resp_send_err(r, HTTPD_401_UNAUTHORIZED, "Unauthorized");
    if (r->content_len < 1 || r->content_len > 384) return httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, "Bad size");
    char body[385]{}; int read = 0;
    while (read < r->content_len) {
        int n = httpd_req_recv(r, body + read, r->content_len - read);
        if (n <= 0) return ESP_FAIL;
        read += n;
    }
    auto *j = cJSON_Parse(body);
    auto *id = cJSON_GetObjectItemCaseSensitive(j, "command_id");
    if (!cJSON_IsString(id) || strlen(id->valuestring) != 32 || strspn(id->valuestring, "0123456789abcdef") != 32) {
        cJSON_Delete(j); return httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, "Expected 32 hex command id");
    }
    Command command{}; snprintf(command.id, sizeof(command.id), "%s", id->valuestring);
    if (!strcmp(r->uri,"/expression")) {
        auto *name=cJSON_GetObjectItemCaseSensitive(j,"expression");
        auto *duration=cJSON_GetObjectItemCaseSensitive(j,"duration_ms");
        auto *gaze=cJSON_GetObjectItemCaseSensitive(j,"gaze");
        auto *side=cJSON_GetObjectItemCaseSensitive(j,"side");
        bool ok=cJSON_IsString(name) && face::valid(name->valuestring) && cJSON_IsNumber(duration)
            && duration->valuedouble>=400 && duration->valuedouble<=30000
            && std::floor(duration->valuedouble)==duration->valuedouble;
        if(gaze && (!cJSON_IsString(gaze) || (strcmp(gaze->valuestring,"center") && strcmp(gaze->valuestring,"left")
            && strcmp(gaze->valuestring,"right") && strcmp(gaze->valuestring,"up") && strcmp(gaze->valuestring,"down"))))ok=false;
        if(side && (!cJSON_IsString(side) || (strcmp(side->valuestring,"left") && strcmp(side->valuestring,"right"))))ok=false;
        if(!ok){cJSON_Delete(j);return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Invalid expression options");}
        snprintf(command.expression,sizeof(command.expression),"%s",name->valuestring);
        command.duration=duration->valueint;
        if(gaze){
            if(!strcmp(gaze->valuestring,"left"))command.gaze_x=-1;
            if(!strcmp(gaze->valuestring,"right"))command.gaze_x=1;
            if(!strcmp(gaze->valuestring,"up"))command.gaze_y=-1;
            if(!strcmp(gaze->valuestring,"down"))command.gaze_y=1;
        }
        if(side && !strcmp(side->valuestring,"right"))command.side=1;
    }
    command.deadline=ms()+3000;
    if(!strcmp(r->uri,"/sound")){
        auto *sound=cJSON_GetObjectItemCaseSensitive(j,"sound");
        auto *volume=cJSON_GetObjectItemCaseSensitive(j,"volume");
        if(!cJSON_IsString(sound) || strcmp(sound->valuestring,"bell") || !cJSON_IsNumber(volume)
            || volume->valuedouble<0 || volume->valuedouble>70 || std::floor(volume->valuedouble)!=volume->valuedouble){
            cJSON_Delete(j);return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Expected bell and integer volume 0..70");
        }
        if(!body::status().speaker){cJSON_Delete(j);return unavailable(r,"Speaker unavailable");}
        command.sound_only=true;command.volume=volume->valueint;
        snprintf(command.expression,sizeof(command.expression),"bell");
    }
    cJSON_Delete(j);
    bool duplicate = false;
    for (auto &previous : recent_commands) if (!strcmp(previous.id, command.id)) {
        if(strcmp(previous.expression,command.expression) || previous.duration!=command.duration
            || previous.gaze_x!=command.gaze_x || previous.gaze_y!=command.gaze_y || previous.side!=command.side
            || previous.sound_only!=command.sound_only || previous.volume!=command.volume) {
            httpd_resp_set_status(r,"409 Conflict");return httpd_resp_send(r,"Command ID already used",HTTPD_RESP_USE_STRLEN);
        }
        duplicate=true;
    }
    if (!duplicate) {
        if (xQueueSend(commands, &command, 0) != pdTRUE)
            return unavailable(r, "Blink queue full");
        recent_commands[recent_index++ % 16]=command;
    }
    j = cJSON_CreateObject();
    cJSON_AddStringToObject(j, "command_id", command.id);
    cJSON_AddStringToObject(j, "boot_id", boot_id);
    cJSON_AddBoolToObject(j, "queued", true);
    cJSON_AddBoolToObject(j, "duplicate", duplicate);
    cJSON_AddStringToObject(j,"expression",command.expression);
    cJSON_AddNumberToObject(j,"duration_ms",command.duration);
    return respond(r, j);
}

static esp_err_t tuning_handler(httpd_req_t *r) {
    if(!authorized(r))return httpd_resp_send_err(r,HTTPD_401_UNAUTHORIZED,"Unauthorized");
    if(r->content_len<2 || r->content_len>192)return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Bad size");
    char text[193]{};int offset=0;
    while(offset<r->content_len){int n=httpd_req_recv(r,text+offset,r->content_len-offset);if(n<=0)return ESP_FAIL;offset+=n;}
    auto *j=cJSON_Parse(text);bool valid=cJSON_IsObject(j);int mute=-1,limit=-1,gain=-1,aec=-1;
    cJSON *item=nullptr;
    cJSON_ArrayForEach(item,j){
        if(item->string && !strcmp(item->string,"aec_enabled") && cJSON_IsBool(item) && aec<0){aec=cJSON_IsTrue(item)?1:0;continue;}
        if(!item->string || !cJSON_IsNumber(item) || !std::isfinite(item->valuedouble) || std::floor(item->valuedouble)!=item->valuedouble){valid=false;break;}
        if(!strcmp(item->string,"mic_mute_ms") && mute<0 && item->valuedouble>=0 && item->valuedouble<=30000)mute=item->valueint;
        else if(!strcmp(item->string,"usb_volume_limit") && limit<0 && item->valuedouble>=0 && item->valuedouble<=100)limit=item->valueint;
        else if(!strcmp(item->string,"mic_gain_db") && gain<0 && item->valuedouble>=0 && item->valuedouble<=24 && item->valueint%6==0)gain=item->valueint;
        else {valid=false;break;}
    }
    cJSON_Delete(j);
    if(!valid || (mute<0 && limit<0 && gain<0 && aec<0))return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Invalid audio tuning options");
    if(mute>=0)usb_mic_test_mute(mute);
    if(limit>=0)body::usb_volume_limit(limit);
    if(gain>=0)usb_mic_gain(gain);
    if(aec>=0)usb_aec_enable(aec!=0);
    return httpd_resp_send(r,"{\"accepted\":true,\"persistent\":false}",HTTPD_RESP_USE_STRLEN);
}

static esp_err_t audio_handler(httpd_req_t *r) {
    if(!authorized(r))return httpd_resp_send_err(r,HTTPD_401_UNAUTHORIZED,"Unauthorized");
    char session[34]{};
    if(httpd_req_get_hdr_value_str(r,"X-Audio-Session",session,sizeof(session))!=ESP_OK
       || strlen(session)!=32 || strspn(session,"0123456789abcdef")!=32)
        return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Invalid session");
    bool ok=false;
    if(!strcmp(r->uri,"/audio")){
        if(r->content_len<2 || r->content_len>4800 || r->content_len%2)
            return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Expected up to 100ms PCM16 mono 24kHz");
        static int16_t pcm[2400];int offset=0;
        while(offset<r->content_len){
            int n=httpd_req_recv(r,reinterpret_cast<char*>(pcm)+offset,r->content_len-offset);
            if(n<=0)return ESP_FAIL;
            offset+=n;
        }
        ok=body::audio_push(session,pcm,offset/2);
    }else{
        if(r->content_len)return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Expected empty body");
        ok=!strcmp(r->uri,"/audio-start") ? body::audio_start(session):body::audio_stop(session);
    }
    if(!ok)return unavailable(r,"Audio unavailable, expired or queue full");
    return httpd_resp_send(r,"{\"accepted\":true}",HTTPD_RESP_USE_STRLEN);
}

#include "pad.hpp"
static esp_err_t frame_handler(httpd_req_t *r) {
    if (!authorized(r)) return httpd_resp_send_err(r, HTTPD_401_UNAUTHORIZED, "Unauthorized");
    if (!bsp_display_lock(1000)) return unavailable(r, "Display busy");
    if(pad::phase!=pad::closed) { bsp_display_unlock(); return unavailable(r,"Private page"); }
    lv_draw_buf_t *frame = lv_snapshot_take(lv_screen_active(), LV_COLOR_FORMAT_RGB565);
    bsp_display_unlock();
    if (!frame) return unavailable(r, "Snapshot unavailable");
    char width[12], height[12], stride[12];
    snprintf(width, sizeof(width), "%u", (unsigned)frame->header.w);
    snprintf(height, sizeof(height), "%u", (unsigned)frame->header.h);
    snprintf(stride, sizeof(stride), "%u", (unsigned)frame->header.stride);
    httpd_resp_set_type(r, "application/octet-stream");
    httpd_resp_set_hdr(r, "X-Width", width); httpd_resp_set_hdr(r, "X-Height", height);
    httpd_resp_set_hdr(r, "X-Stride", stride);
    esp_err_t result = httpd_resp_send(r, reinterpret_cast<const char *>(frame->data), frame->header.stride * frame->header.h);
    bsp_display_lock(0); lv_draw_buf_destroy(frame); bsp_display_unlock();
    return result;
}

static void wifi_event(void *, esp_event_base_t base, int32_t id, void *data) {
    if (base == WIFI_EVENT && (id == WIFI_EVENT_STA_START || id == WIFI_EVENT_STA_DISCONNECTED)) {
        if(id==WIFI_EVENT_STA_DISCONNECTED) {
            portENTER_CRITICAL(&state_lock);
            snprintf(ip_text,sizeof(ip_text),"Reconnecting...");
            last_contact=0;
            portEXIT_CRITICAL(&state_lock);
        }
        esp_wifi_connect();
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        auto *e = static_cast<ip_event_got_ip_t *>(data);
        portENTER_CRITICAL(&state_lock);
        snprintf(ip_text, sizeof(ip_text), IPSTR, IP2STR(&e->ip_info.ip));
        portEXIT_CRITICAL(&state_lock);
        printf("ELIAS_IP " IPSTR " MAC %s\n", IP2STR(&e->ip_info.ip), mac);
    }
}

static void touch(lv_event_t *event) {
    if(offline){
        if(lv_event_get_code(event)!=LV_EVENT_PRESSED)return;
        if(!active.id[0]){
            Command local{};
            snprintf(local.expression,sizeof(local.expression),"wink");
            snprintf(local.id,sizeof(local.id),"%s",test_id);
            local.duration=2300;
            local.deadline=ms()+2000;
            xQueueSend(commands,&local,0);
        }
        return;
    }
    lv_point_t p{}; lv_indev_get_point(bsp_display_get_input_dev(), &p);
    pad::handle(lv_event_get_code(event),p.x,p.y);
}
static void draw_face(lv_event_t *event) {
    auto *layer=lv_event_get_layer(event);
    if(pad::phase!=pad::closed) { pad::draw(layer); return; }
    if(active.id[0]) face::draw(layer,paint);
    else {
        if(!offline) pad::home_controls(layer);
        // Static status artwork, not an expression selected by the chat.
        for(int cx : {108,260}) face::arc(layer,cx,190,43,25,155,9,0x657F83);
    }
}
static void animate(lv_timer_t *) {
    const int64_t now=ms();
    if(active.id[0] && now>=active_end){
        add_event("ACK",active.id,-1,-1,active.expression); active={};
    }
    pad::tick(now);
    Command incoming;
    while(xQueueReceive(commands,&incoming,0)==pdTRUE){
        if(now>incoming.deadline){add_event("EXPIRED",incoming.id,-1,-1,incoming.expression);continue;}
        if(incoming.sound_only){
            if(!body::bell(incoming.id,incoming.volume))add_event("SOUND_FAILED",incoming.id);
            continue;
        }
        if(pad::phase==pad::network) pad::show(pad::closed);
        if(pad::phase!=pad::closed) {
            add_event("CANCELLED",incoming.id,-1,-1,incoming.expression);
            continue;
        }
        if(active.id[0])add_event("CANCELLED",active.id,-1,-1,active.expression);
        active=incoming;active_start=now;active_end=now+active.duration;
        add_event("FACE_STARTED",active.id,-1,-1,active.expression);
        if(!strcmp(active.expression,"tink") && !body::bell(active.id))add_event("SOUND_FAILED",active.id);
    }
    if(pad::phase!=pad::closed) return;
    paint={};
    if(active.id[0]){
        snprintf(paint.name,sizeof(paint.name),"%s",active.expression);
        paint.age=now-active_start;paint.gaze_x=active.gaze_x;paint.gaze_y=active.gaze_y;paint.side=active.side;
    }
    paint.idle_blink=1; // Only explicitly selected expressions animate.
    portENTER_CRITICAL(&state_lock);
    snprintf(reported_face,sizeof(reported_face),"%s",active.id[0] ? paint.name : "waiting");
    reported_remaining=active.id[0] ? std::max<int64_t>(0,active_end-now):0;
    reported_touch=false;
    portEXIT_CRITICAL(&state_lock);
    auto update_label=[](lv_obj_t *label,const char *text){
        if(strcmp(lv_label_get_text(label),text))lv_label_set_text(label,text);
    };
    // Network details are visible only on the local Settings page.
    const bool showing_face = active.id[0] != 0;
    update_label(caption, showing_face ? (!strcmp(active.id,test_id) ? "Local test wink" : "") : (offline ? "Tap anywhere to wink" : ""));
    update_label(footer,offline ? "USB / local demo" : "");
    update_label(address,offline ? "Boop & Chat" : "");
    // Static idle art needs one repaint on entry, not 50 per second.
    static bool was_active=true;
    if(showing_face!=was_active) pad::repaint();
    else if(showing_face){
        lv_area_t face_area={32,36,335,357};
        lv_obj_invalidate_area(lv_screen_active(),&face_area);
    }
    was_active=active.id[0]!=0;
}
extern "C" void app_main() {
    // Never erase NVS on an initialization error; preserve the existing data.
    ESP_ERROR_CHECK(nvs_flash_init());
    history_mutex = xSemaphoreCreateMutex(); commands = xQueueCreate(4, sizeof(Command));
    uint8_t raw[6]; esp_read_mac(raw, ESP_MAC_WIFI_STA);
    snprintf(mac, sizeof(mac), "%02x:%02x:%02x:%02x:%02x:%02x", raw[0],raw[1],raw[2],raw[3],raw[4],raw[5]);
    snprintf(boot_id, sizeof(boot_id), "%08lx%08lx", (unsigned long)esp_random(), (unsigned long)esp_random());
    Setup local{};
    memcpy(&local,(const void*)&settings,sizeof local);
    memcpy(pairing_key,local.token,sizeof pairing_key);
    offline=!local.ssid[0] || strlen(pairing_key)!=64;
    bsp_display_start(); bsp_display_brightness_set(55);
    bsp_display_lock(0);
    auto *screen = lv_screen_active();
    lv_obj_set_style_bg_color(screen, lv_color_hex(0x050B12), 0);
    lv_obj_add_flag(screen, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_remove_flag(screen, LV_OBJ_FLAG_SCROLLABLE);
    for(auto code:{LV_EVENT_PRESSED,LV_EVENT_PRESSING,LV_EVENT_PRESS_LOST,LV_EVENT_RELEASED})
        lv_obj_add_event_cb(screen,touch,code,nullptr);
    lv_display_add_event_cb(lv_display_get_default(),pad::refreshed,LV_EVENT_REFR_READY,nullptr);
    lv_obj_add_event_cb(screen, draw_face, LV_EVENT_DRAW_MAIN, nullptr);
    caption = lv_label_create(screen); lv_obj_set_style_text_font(caption, &lv_font_montserrat_20, 0);
    lv_obj_set_style_text_color(caption, lv_color_hex(0xE8EFEB), 0);
    lv_obj_align(caption, LV_ALIGN_TOP_MID, 0, 57);
    footer = lv_label_create(screen); lv_obj_set_style_text_color(footer, lv_color_hex(0x91AEA9), 0);
    lv_obj_align(footer, LV_ALIGN_BOTTOM_MID, 0, -60);
    address = lv_label_create(screen); lv_obj_set_style_text_color(address, lv_color_hex(0x657F83), 0);
    lv_obj_align(address, LV_ALIGN_BOTTOM_MID, 0, -34);
    lv_timer_create(animate, 20, nullptr); bsp_display_unlock();
    body::start(body_event);
    if(offline)return;
    ESP_ERROR_CHECK(esp_netif_init()); ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();
    wifi_init_config_t init = WIFI_INIT_CONFIG_DEFAULT(); ESP_ERROR_CHECK(esp_wifi_init(&init));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, wifi_event, nullptr));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, wifi_event, nullptr));
    wifi_config_t wifi{};
    snprintf(reinterpret_cast<char *>(wifi.sta.ssid), sizeof(wifi.sta.ssid), "%.31s", local.ssid);
    snprintf(reinterpret_cast<char *>(wifi.sta.password), sizeof(wifi.sta.password), "%.63s", local.password);
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA)); ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wifi));
    ESP_ERROR_CHECK(esp_wifi_start()); ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
    httpd_config_t cfg = HTTPD_DEFAULT_CONFIG(); cfg.stack_size = 16384; cfg.lru_purge_enable = true; cfg.max_uri_handlers=14;
    httpd_handle_t server; ESP_ERROR_CHECK(httpd_start(&server, &cfg));
    httpd_uri_t notes{}; notes.uri="/notes"; notes.method=HTTP_GET; notes.handler=pad::read_note;
    ESP_ERROR_CHECK(httpd_register_uri_handler(server,&notes));
    notes.method=HTTP_POST; notes.handler=pad::send_note;
    ESP_ERROR_CHECK(httpd_register_uri_handler(server,&notes));
    httpd_uri_t sketch{}; sketch.uri="/sketch"; sketch.method=HTTP_GET; sketch.handler=pad::read_page;
    ESP_ERROR_CHECK(httpd_register_uri_handler(server,&sketch));
    sketch.method=HTTP_POST; sketch.handler=pad::send_page;
    ESP_ERROR_CHECK(httpd_register_uri_handler(server,&sketch));
    httpd_uri_t state{}; state.uri="/state"; state.method=HTTP_GET; state.handler=state_handler;
    httpd_uri_t tink{}; tink.uri="/tink"; tink.method=HTTP_POST; tink.handler=tink_handler;
    ESP_ERROR_CHECK(httpd_register_uri_handler(server, &state));
    ESP_ERROR_CHECK(httpd_register_uri_handler(server, &tink));
    httpd_uri_t expression{}; expression.uri="/expression"; expression.method=HTTP_POST; expression.handler=tink_handler;
    ESP_ERROR_CHECK(httpd_register_uri_handler(server, &expression));
    httpd_uri_t sound{}; sound.uri="/sound"; sound.method=HTTP_POST; sound.handler=tink_handler;
    ESP_ERROR_CHECK(httpd_register_uri_handler(server, &sound));
    httpd_uri_t tuning{}; tuning.uri="/audio-tuning"; tuning.method=HTTP_POST; tuning.handler=tuning_handler;
    ESP_ERROR_CHECK(httpd_register_uri_handler(server,&tuning));
    httpd_uri_t frame{}; frame.uri="/frame"; frame.method=HTTP_GET; frame.handler=frame_handler;
    ESP_ERROR_CHECK(httpd_register_uri_handler(server, &frame));
    for(const char *path:{"/audio-start","/audio","/audio-stop"}){
        httpd_uri_t audio{};audio.uri=path;audio.method=HTTP_POST;audio.handler=audio_handler;
        ESP_ERROR_CHECK(httpd_register_uri_handler(server,&audio));
    }
    printf("ELIAS_READY boot=%s mac=%s\n", boot_id, mac);
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(10000));
        char current_ip[32];
        portENTER_CRITICAL(&state_lock); memcpy(current_ip, ip_text, sizeof(current_ip)); portEXIT_CRITICAL(&state_lock);
        printf("ELIAS_IP %s MAC %s\n", current_ip, mac);
    }
}
