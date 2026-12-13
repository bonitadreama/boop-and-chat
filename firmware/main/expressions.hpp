// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include <cmath>
#include <cstring>
#include <algorithm>
#include "lvgl.h"

namespace face {
constexpr const char *names[] = {"neutral", "blink", "suspicious", "wink", "happy",
    "chompy", "side-eye", "wide", "soft", "sleepy", "booped", "tink", "thinking", "chaos",
    "smug", "curious", "heart-eyes"};
inline bool valid(const char *name) {
    for (auto n : names) if (!strcmp(n, name)) return true;
    return false;
}
struct Paint {
    char name[20] = "neutral";
    int age = 0, gaze_x = 0, gaze_y = 0, side = -1;
    float idle_blink = 1;
    bool tracking = false;
    int touch_x = 184, touch_y = 205;
};
constexpr uint32_t bg=0x050B12, cyan=0x65E9DE, gold=0xFFC976, dark=0x071A23, white=0xF4FFFB;
inline void box(lv_layer_t *l, int x, int y, int w, int h, int radius, uint32_t color) {
    if (w <= 0 || h <= 0) return;
    lv_draw_rect_dsc_t d; lv_draw_rect_dsc_init(&d);
    d.bg_color=lv_color_hex(color); d.bg_opa=LV_OPA_COVER; d.radius=radius;
    lv_area_t a={x,y,x+w-1,y+h-1}; lv_draw_rect(l,&d,&a);
}
inline void line(lv_layer_t *l,int x1,int y1,int x2,int y2,int width,uint32_t color) {
    lv_draw_line_dsc_t d; lv_draw_line_dsc_init(&d);
    d.p1.x=x1; d.p1.y=y1; d.p2.x=x2; d.p2.y=y2; d.width=width;
    d.color=lv_color_hex(color); d.opa=LV_OPA_COVER; d.round_start=1; d.round_end=1;
    lv_draw_line(l,&d);
}
inline void arc(lv_layer_t *l,int x,int y,int r,int start,int end,int width,uint32_t color) {
    lv_draw_arc_dsc_t d; lv_draw_arc_dsc_init(&d); d.center={x,y}; d.radius=r;
    d.start_angle=start; d.end_angle=end; d.width=width; d.rounded=1;
    d.color=lv_color_hex(color); d.opa=LV_OPA_COVER; lv_draw_arc(l,&d);
}
inline float blink(int age) {
    if (age < 0 || age >= 340) return 1;
    if (age < 100) return 1.f-.96f*age/100;
    if (age < 180) return .04f;
    return .04f+.96f*(age-180)/160;
}
inline void heart(lv_layer_t *l,int cx,int cy,uint32_t color) {
    // Filled heart built from rounded lobes and horizontal strokes.
    box(l,cx-43,cy-31,47,47,23,color);
    box(l,cx-4,cy-31,47,47,23,color);
    for(int y=0;y<52;++y){
        int half=std::max(1,43*(52-y)/52);
        box(l,cx-half,cy+y,half*2,1,0,color);
    }
    box(l,cx-27,cy-20,10,14,5,white);
}
inline void draw(lv_layer_t *l,const Paint &p) {
    auto is=[&](const char *n){return !strcmp(p.name,n);};
    const bool happy=is("happy") || is("chompy");
    float closure=p.idle_blink;
    if (is("blink")) closure=blink(p.age);
    if (is("suspicious")) closure=blink(p.age < 550 ? p.age : p.age-550);
    if (is("tink")) closure=blink(p.age);
    for (int i=0;i<2;++i) {
        int cx=i ? 259:109, cy=205, w=110, h=130, ph=78, pw=46;
        uint32_t color=is("booped") || is("tink") ? gold:cyan;
        int gx=p.gaze_x*23, gy=p.gaze_y*15;
        if(is("heart-eyes")){heart(l,cx,cy-12,0xF49BC4);continue;}
        if(is("smug")){h=i ? 68:84;ph=42;gy=5;color=0xA4E6CF;}
        if(is("curious")){h=i ? 142:105;w=i ? 116:102;ph=i ? 72:60;cy=i ? 197:211;gy=p.gaze_y ? gy:-9;}
        if (is("soft")) {h=96;ph=58;color=0xA4E6CF;}
        if (is("sleepy")) {h=62;ph=39;gy=12;color=0x8AC4D7;}
        if (is("side-eye") || is("suspicious")) {h=i ? 82:96;ph=55;gx=p.gaze_x ? gx:24;}
        if (is("wide")) {w=122;h=158;pw=39;ph=47;}
        if (is("booped")) {h=92+int(8*std::sin(p.age/120.f));ph=57;}
        if (is("thinking")) {h=112;ph=67;gx=int(17*std::sin(p.age/650.f));gy=-5;}
        if (is("chaos")) {
            h=110+int(25*std::sin(p.age/310.f+i*2));
            gx=int(21*std::sin(p.age/470.f+i)); gy=int(12*std::cos(p.age/380.f+i));
            color=i ? 0xE9A5DB:gold;
        }
        if (p.tracking) {
            gx=std::clamp(int((p.touch_x-cx)*.18f),-24,24);
            gy=std::clamp(int((p.touch_y-cy)*.12f),-18,18);
        }
        const bool wink=is("wink") && (i == (p.side < 0 ? 0:1));
        if (happy || wink) {
            if (happy) {
                line(l,cx-36,cy+12,cx,cy-14,12,color);
                line(l,cx,cy-14,cx+36,cy+12,12,color);
            } else {
                arc(l,cx,cy+27,42,220,320,11,color);
                line(l,cx+27,cy-5,cx+42,cy-17,7,color);
            }
            continue;
        }
        h=std::max(6,int(h*closure));
        box(l,cx-w/2,cy-h/2,w,h,std::min(w,h)/2,color);
        if (h>24) {
            ph=std::min(ph,h-14);
            gx=std::clamp(gx,-(w-pw)/2+7,(w-pw)/2-7);
            gy=std::clamp(gy,-(h-ph)/2+5,(h-ph)/2-5);
            box(l,cx+gx-pw/2,cy+gy-ph/2,pw,ph,std::min(pw,ph)/2,dark);
            if (ph>28) box(l,cx+gx-pw/2+8,cy+gy-ph/2+10,11,14,6,white);
        }
        if (is("side-eye") || is("suspicious"))
            line(l,cx-40,cy-h/2-17+(i ? 0:9),cx+38,cy-h/2-17+(i ? 9:0),6,color);
        if (is("sleepy")) line(l,cx-49,cy-h/2+3,cx+49,cy-h/2+3,7,bg);
        if(is("smug"))line(l,cx-39,cy-h/2-16,cx+37,cy-h/2-24,6,color);
        if(is("curious") && i)arc(l,cx,cy-49,39,220,320,6,color);
    }
    if (is("happy")) arc(l,184,271,38,30,150,8,cyan);
    if (is("chompy")) {
        int h=64+int(16*std::sin(p.age/180.f));
        box(l,142,275,84,h,35,cyan); box(l,150,283,68,h-16,29,dark);
        box(l,162,283,15,15,3,white); box(l,191,283,15,15,3,white);
        box(l,167,275+h-23,34,12,6,0xE6A3B6);
    }
    if (is("soft")) arc(l,184,278,24,35,145,5,0xA4E6CF);
    if(is("smug")){arc(l,184,281,32,15,105,6,0xA4E6CF);line(l,212,287,222,280,5,0xA4E6CF);}
    if(is("curious")){box(l,177,301,18,24,9,cyan);box(l,182,306,8,14,4,bg);}
    if(is("heart-eyes")){
        arc(l,184,272,35,25,155,7,0xF49BC4);
        line(l,75,277,83,285,4,0xF49BC4);line(l,88,277,96,285,4,0xF49BC4);
        line(l,272,277,280,285,4,0xF49BC4);line(l,285,277,293,285,4,0xF49BC4);
    }
    if (is("wide")) {box(l,171,302,26,34,13,cyan);box(l,178,309,12,20,6,bg);}
    if (is("sleepy")) {
        line(l,307,125,321,125,3,0x8AC4D7); line(l,321,125,307,139,3,0x8AC4D7);
        line(l,307,139,321,139,3,0x8AC4D7);
    }
    if (is("thinking")) for(int i=0;i<3;++i) {
        int size=5+int(3*(1+std::sin(p.age/240.f-i*1.8f)));
        box(l,162+i*22-size/2,318-size/2,size,size,size/2,cyan);
    }
    if (is("tink")) {
        int dx=int(6*std::sin(p.age/80.f)*std::exp(-p.age/1100.f));
        box(l,162+dx,294,44,38,21,gold); box(l,157+dx,324,54,8,4,gold);
        box(l,179+dx,333,10,9,5,gold); box(l,179+dx,286,10,10,5,0xE9A5DB);
        arc(l,184+dx,315,40,190,235,3,gold); arc(l,184+dx,315,40,305,350,3,gold);
    }
    if (is("chaos")) {
        line(l,156,308,171,320,6,gold);line(l,171,320,187,307,6,gold);
        line(l,187,307,203,320,6,0xE9A5DB);line(l,203,320,216,307,6,0xE9A5DB);
    }
}
} // namespace face
