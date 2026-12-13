// SPDX-License-Identifier: GPL-3.0-only
#pragma once
// One square page in RAM. Coordinates are bytes, top left to bottom right.
// A slash lifts the pen. Every other group of four hex digits encodes x,y.
#include <initializer_list>
#include <cstdint>
#include <cstring>

namespace sketch {
constexpr int capacity=192, max_strokes=16, wire_size=capacity*4+max_strokes;
struct Point { uint8_t x,y; bool start; };
struct Drawing {
    Point points[capacity]{};
    int count=0, strokes=0;
    constexpr bool append(int x,int y,bool start) {
        if(count==capacity || (start && strokes==max_strokes) || (!count && !start)
           || x<0 || x>255 || y<0 || y>255) return false;
        points[count++]={uint8_t(x),uint8_t(y),start};
        if(start) ++strokes;
        return true;
    }
    constexpr void undo() {
        if(!count) return;
        while(count && !points[--count].start) {}
        --strokes;
    }
    // Collapse near-collinear samples, keeping corners and the latest tip.
    constexpr bool ink(int x,int y,bool start) {
        if(!start && count) {
            Point b=points[count-1];
            int dx=x-b.x,dy=y-b.y;
            if(dx*dx+dy*dy<4) return true;
            if(!b.start) {
                Point a=points[count-2];
                int u=b.x-a.x,v=b.y-a.y;
                int cross=u*dy-v*dx;
                if(u*dx+v*dy>0 && u*u+v*v<900 &&
                   int64_t(cross)*cross<=2*((x-a.x)*(x-a.x)+(y-a.y)*(y-a.y))) {
                    points[count-1]={uint8_t(x),uint8_t(y),false};
                    return true;
                }
            }
        }
        return append(x,y,start);
    }
    constexpr void encode(char *out) const {
        const char hex[]="0123456789abcdef";
        for(int i=0;i<count;++i) {
            auto p=points[i];
            if(i && p.start) *out++='/';
            for(uint8_t v:{p.x,p.y}) { *out++=hex[v>>4]; *out++=hex[v&15]; }
        }
        *out=0;
    }
    constexpr bool decode(const char *s) {
        count=strokes=0;
        bool start=true;
        while(*s) {
            if(*s=='/') {
                if(start) return false;
                start=true; ++s; continue;
            }
            unsigned xy=0;
            for(int j=0;j<4;++j) {
                char c=*s++;
                if(c>='0' && c<='9') xy=xy*16+c-'0';
                else if(c>='a' && c<='f') xy=xy*16+c-'a'+10;
                else return false;
            }
            if(!append(xy>>8,xy&255,start)) return false;
            start=false;
        }
        return !start;
    }
};
}

// Compile these checks with the actual ESP32 toolchain.
namespace sketch {
constexpr bool check_page() {
    Drawing d;
    if(!d.ink(0,0,true) || !d.ink(5,5,false) || !d.ink(10,10,false) || d.count!=2) return false;
    if(!d.ink(0,10,false) || d.count!=3 || !d.ink(90,50,true)) return false;
    d.undo();
    if(d.count!=3 || d.strokes!=1) return false;
    if(d.decode("000") || d.decode("/ffff") || d.decode("ffff/") || d.decode("ffff//0000")) return false;
    if(!d.decode("0000ffff/ff00") || d.strokes!=2 || d.points[1].y!=255 || !d.points[2].start) return false;
    d={};
    for(int i=0;i<capacity;++i) if(!d.append(i,255-i,i%12==0)) return false;
    if(d.append(0,0,false)) return false;
    char wire[wire_size]{};
    d.encode(wire);
    if(wire[wire_size-1]!=0 || !d.decode(wire) || d.count!=capacity || d.strokes!=max_strokes) return false;
    for(int i=0;i<capacity;++i) if(d.points[i].x!=i || d.points[i].y!=255-i || d.points[i].start!=(i%12==0)) return false;
    for(int i=0;i<max_strokes;++i) d.undo();
    return !d.count && !d.strokes;
}
static_assert(check_page(),"Drawing codec or stroke editing failed");
}
