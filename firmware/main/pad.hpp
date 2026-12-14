// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "drawing.hpp"
// Included by eyes.cpp. LVGL owns page state. HTTP copies bounded values
// under the display lock and never calls the renderer or waits for a reply.
namespace pad {
using sketch::Drawing;
enum Phase { closed, network, drafting, shared, queued, displaying, displayed, gallery };
static Phase phase=closed;
static Drawing mine,answer;
static char ticket[33]{},reply_id[33]{};
static int64_t until=0;
static bool tracing=false, pen=false, full=false, rendered=false;
static int pressed=0;
static uint32_t reply_color=face::cyan;
constexpr int left=40,top=83,size=288;
constexpr uint32_t paper=0x122935,pink=0xFF9FC8,muted=0x94AEB9;

static void repaint() { lv_obj_invalidate(lv_screen_active()); }
static char board_ip[32]{};
static bool linked=false;
static void refresh_network(int64_t now) {
    char current[sizeof(ip_text)];
    portENTER_CRITICAL(&state_lock);
    memcpy(current,ip_text,sizeof(current));
    const auto contact=last_contact;
    portEXIT_CRITICAL(&state_lock);
    const bool recent=contact && now-contact<5000;
    if(recent!=linked || strcmp(current,board_ip)) {
        linked=recent;
        memcpy(board_ip,current,sizeof(board_ip));
        repaint();
    }
}
#include "notes.hpp"
static void show(Phase next) {
    reset_note();
    phase=next;
    tracing=pen=full=rendered=false; pressed=0;
    until=ms()+(next==drafting ? 300000 : 120000);
    if(next==network) { until=ms()+60000; refresh_network(ms()); }
    if(next==drafting || next==closed || next==gallery) {
        mine={}; answer={}; ticket[0]=reply_id[0]=0;
    }
    for(auto label:{caption,footer,address}) {
        if(next==closed) lv_obj_remove_flag(label,LV_OBJ_FLAG_HIDDEN);
        else lv_obj_add_flag(label,LV_OBJ_FLAG_HIDDEN);
    }
    repaint();
}
static void tick(int64_t now) {
    if(phase==closed) return;
    if(now>=until) { show(closed); return; }
    if(phase==network) { refresh_network(now); return; }
    if(phase==queued) show(displaying);
    advance(now);
}
static void refreshed(lv_event_t *) {
    if(phase==displaying && rendered) phase=displayed;
}
static void text(lv_layer_t *l,int x,int y,int w,const char *s,uint32_t color,bool large=false) {
    lv_draw_label_dsc_t d; lv_draw_label_dsc_init(&d);
    d.text=s; d.font=large?&lv_font_montserrat_20:&lv_font_montserrat_16;
    d.color=lv_color_hex(color); d.align=LV_TEXT_ALIGN_CENTER;
    lv_area_t a={x,y,x+w-1,y+26}; lv_draw_label(l,&d,&a);
}
static void button(lv_layer_t *l,int x,int w,const char *name,bool primary=false) {
    face::box(l,x,378,w,49,17,primary?face::cyan:0x203B4A);
    text(l,x,393,w,name,primary?face::dark:face::white);
}
// Large forgiving targets. Only the middle band sends face touches.
static void lower_button(lv_layer_t *l,const char *name) {
    face::box(l,54,341,260,78,27,0x193445);
    text(l,54,368,260,name,face::white,true);
}
static void home_controls(lv_layer_t *l) {
    for(int x:{28,192}) {
        face::box(l,x,32,148,74,25,0x193445);
        text(l,x,57,148,x==28?"Draw":"Notes",x==28?face::cyan:pink,true);
    }
    lower_button(l,"Settings");
}
static void draw(lv_layer_t *l) {
    if(phase==network) {
        text(l,0,45,368,"Settings",face::white,true);
        face::box(l,24,97,320,202,25,paper);
        text(l,24,120,320,"Wi-Fi address",muted);
        text(l,24,150,320,board_ip,face::white,true);
        text(l,24,210,320,"Windows bridge",muted);
        text(l,24,239,320,linked?"Connected":"Waiting",linked?face::cyan:face::gold,true);
        lower_button(l,"Back");
        return;
    }
    bool reply=phase==displaying || phase==displayed;
    bool edit=phase==drafting;
    bool archive=phase==gallery;
    if(archive) {
        text(l,0,19,368,number?title:"Touch Notes",face::white,true);
        if(number) {
            text(l,28,49,140,stamp,muted);
            text(l,155,49,190,!mine.count?"Reply":own?"Yours / tap to flip":"Reply / tap to flip",face::gold);
        } else text(l,0,49,368,request_id[0]?"Connect Boop & Chat on PC":"No saved notes yet",muted);
    } else {
    text(l,0,23,368,edit?"Sketchbook":reply?"Reply":"Shared sketch",face::white,true);
    text(l,0,51,368,edit?(full?"Page full - undo or send":"Private until you send"):
         reply?(number?"Saved on PC":request_id[0]?"Saving - keep bridge connected":"Save keeps both drawings"):"Ask your chat to look",edit?muted:face::gold);
    }
    if(archive) reply=!own;
    face::box(l,left-5,top-5,size+10,size+10,14,paper);
    for(int x=left+16;x<left+size;x+=32)
        for(int y=top+16;y<top+size;y+=32)
            face::box(l,x,y,2,2,1,0x304A54);
    const auto &page=reply?answer:mine;
    uint32_t color=reply?reply_color:pink;
    int prev_x=0,prev_y=0;
    for(int i=0;i<(archive?visible:page.count);++i) {
        auto p=page.points[i];
        int x=left+(p.x*287+127)/255,y=top+(p.y*287+127)/255;
        if(p.start) face::box(l,x-2,y-2,5,5,3,color);
        else face::line(l,prev_x,prev_y,x,y,5,color);
        prev_x=x;prev_y=y;
    }
    if(edit) {
        button(l,19,74,"Exit"); button(l,99,74,"Undo");
        button(l,179,74,"Clear"); button(l,259,90,"Send",mine.count>0);
    } else {
        if(archive) {
            button(l,19,74,"Close");
            if(number) {
                if(total>1) { button(l,99,74,"Prev"); button(l,259,90,"Next"); }
                button(l,179,74,"Replay",true);
            } else button(l,192,135,"Retry");
        } else if(reply) {
            button(l,21,98,"Close"); button(l,135,98,"New");
            button(l,249,98,number?"Saved":request_id[0]?"Saving":"Save",!number&&!request_id[0]);
        } else { button(l,41,135,"Close"); button(l,192,135,"New",true); }
    }
    if(phase==displaying) rendered=true;
}
static int hit(int x,int y) {
    if(phase==closed) {
        if(active.id[0]) return 0;
        if(y>=320) return 12;
        if(y<120) return x<180?1:x>=188?6:-1;
        return 0;
    }
    if(phase==network) return y>=320?2:0;
    if(phase==gallery && mine.count && x>=left && x<left+size && y>=top && y<top+size) return 10;
    if(y<378 || y>=427) return 0;
    if(phase==drafting) {
        if(x>=19 && x<93) return 2;
        if(x>=99 && x<173) return 3;
        if(x>=179 && x<253) return 4;
        if(x>=259 && x<349 && mine.count) return 5;
    } else if(phase==gallery) {
        if(x>=19 && x<93) return 2;
        if(!number) return x>=192&&x<327?6:0;
        if(x>=99 && x<173 && total>1) return 7;
        if(x>=179 && x<253) return 8;
        if(x>=259 && x<349 && total>1) return 9;
    } else if(phase==displayed) {
        if(x>=21 && x<119) return 2;
        if(x>=135 && x<233) return 4;
        if(x>=249 && x<347 && !number && !request_id[0]) return 11;
    } else if(phase==shared) {
        if(x>=41 && x<176) return 2;
        if(x>=192 && x<327) return 4;
    }
    return 0;
}
static void handle(lv_event_code_t event,int x,int y) {
    bool inside=x>=left && x<left+size && y>=top && y<top+size;
    if(event==LV_EVENT_PRESSED) {
        pressed=hit(x,y);
        tracing=phase==drafting && inside;
        pen=false;
        if(phase==closed && !pressed) add_event("TAP","",x,y);
    }
    if(event==LV_EVENT_PRESS_LOST) { pressed=0; tracing=pen=false; return; }
    if(phase==drafting && tracing) {
        until=ms()+300000;
        if(!inside) pen=false;
        else if(!full) {
            int u=((x-left)*255+143)/287,v=((y-top)*255+143)/287;
            int px=x,py=y;
            if(pen) {
                const auto &p=mine.points[mine.count-1];
                if(u==p.x && v==p.y) { if(event==LV_EVENT_RELEASED) tracing=pen=false; return; }
                px=left+p.x*287/255; py=top+p.y*287/255;
            }
            if(!mine.ink(u,v,!pen)) { full=true; repaint(); }
            else {
                pen=true;
                lv_area_t a={std::min(px,x)-6,std::min(py,y)-6,std::max(px,x)+6,std::max(py,y)+6};
                lv_obj_invalidate_area(lv_screen_active(),&a);
                if(mine.count==1) repaint();
            }
        }
    }
    if(event!=LV_EVENT_RELEASED) return;
    tracing=pen=false;
    int target=pressed; pressed=0;
    if(target<=0) return;
    // Accept a little drift on release without switching to another button.
    if(hit(x,y)!=target) {
        if(phase==closed && !active.id[0] && (target==1 || target==6)) {
            if(y>=142 || (target==1 ? x>=188 : x<180)) return;
        } else if(!(((phase==closed && !active.id[0] && target==12) ||
                     (phase==network && target==2)) && y>=298)) return;
    }
    switch(target) {
        case 12: show(network); break;
        case 6: show(gallery); ask(0); break;
        case 7: ask((which+1)%total); break;
        case 8: replay(); break;
        case 9: ask((which+total-1)%total); break;
        case 10: own=!own; replay(); break;
        case 11: ask(0); break;
        case 1: case 4: show(drafting); break;
        case 2: show(closed); break;
        case 3: mine.undo(); full=false; until=ms()+300000; repaint(); break;
        case 5:
            for(int i=0;i<4;++i) snprintf(ticket+8*i,9,"%08lx",(unsigned long)esp_random());
            show(shared); break;
    }
}
static esp_err_t read_page(httpd_req_t *r) {
    if(!authorized(r)) return httpd_resp_send_err(r,HTTPD_401_UNAUTHORIZED,"Unauthorized");
    char id[33]{},reply[33]{},wire[sketch::wire_size]{};
    if(!bsp_display_lock(250)) return unavailable(r,"Display busy");
    Phase current=ms()<until && phase!=gallery && phase!=network?phase:closed;
    if(current==shared) mine.encode(wire);
    if(current>=shared) memcpy(id,ticket,sizeof(id));
    if(current>=queued) memcpy(reply,reply_id,sizeof(reply));
    bsp_display_unlock();
    auto *j=cJSON_CreateObject();
    cJSON_AddStringToObject(j,"boot_id",boot_id); cJSON_AddStringToObject(j,"mac",mac);
    cJSON_AddStringToObject(j,"state",current==shared?"sent":current==displayed?"displayed":
                            current>=queued?"pending":"empty");
    if(id[0]) cJSON_AddStringToObject(j,"drawing_id",id);
    if(reply[0]) cJSON_AddStringToObject(j,"reply_id",reply);
    if(wire[0]) cJSON_AddStringToObject(j,"ink",wire);
    return respond(r,j);
}
static esp_err_t send_page(httpd_req_t *r) {
    if(!authorized(r)) return httpd_resp_send_err(r,HTTPD_401_UNAUTHORIZED,"Unauthorized");
    char raw[1100]{};
    if(r->content_len<2 || r->content_len>=sizeof(raw)) return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Size");
    size_t at=0;
    while(at<r->content_len) {
        int n=httpd_req_recv(r,raw+at,r->content_len-at);
        if(n<=0) return ESP_FAIL;
        at+=n;
    }
    auto *j=cJSON_ParseWithOpts(raw,nullptr,true);
    auto get=[j](const char *key){return cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(j,key));};
    auto id=get("drawing_id"),rid=get("reply_id"),wire=get("ink"),color=get("color");
    Drawing page;
    auto token=[](const char *s){return s && strlen(s)==32 && strspn(s,"0123456789abcdef")==32;};
    bool ok=token(id)&&token(rid)&&wire&&page.decode(wire)&&color&&
        (!strcmp(color,"mint") || !strcmp(color,"gold") || !strcmp(color,"pink"));
    if(!ok) { cJSON_Delete(j); return httpd_resp_send_err(r,HTTPD_400_BAD_REQUEST,"Invalid sketch"); }
    if(!bsp_display_lock(250)) { cJSON_Delete(j); return unavailable(r,"Display busy"); }
    ok=phase==shared && ms()<until && !strcmp(ticket,id);
    if(ok) {
        answer=page; memcpy(reply_id,rid,33);
        reply_color=!strcmp(color,"mint")?face::cyan:!strcmp(color,"gold")?face::gold:pink;
        phase=queued;
    }
    bsp_display_unlock();
    cJSON_Delete(j);
    if(!ok) return unavailable(r,"No matching open sketch");
    httpd_resp_set_type(r,"application/json");
    return httpd_resp_sendstr(r,"{\"queued\":true}");
}
}
