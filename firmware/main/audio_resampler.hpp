// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
// 24k -> 16k rational FIR resampler, via 48k intermediate. Low-pass at 7kHz.
// Two independent instances keep microphone and playback reference phase equal.
class Audio24to16 {
    float history[63]{}, taps[63]{};
    unsigned pos=0, phase=0;
public:
    Audio24to16(){
        float sum=0;
        for(int i=0;i<63;++i){
            int n=i-31;
            float sinc=n ? std::sin(2*3.14159265358979323846f*(7000.f/48000.f)*n)/(3.14159265358979323846f*n):2*(7000.f/48000.f);
            taps[i]=sinc*(.5f-.5f*std::cos(2*3.14159265358979323846f*i/62));sum+=taps[i];
        }
        for(auto &tap:taps)tap*=2/sum;
    }
    // Exactly 240 input samples -> 160 output samples, preserving FIR state.
    void convert(const int16_t *in,int16_t *out){
        unsigned used=0;
        for(unsigned i=0;i<240;++i)for(unsigned up=0;up<2;++up){
            history[pos]=up ? 0.f:float(in[i]);
            if(phase==0){
                float value=0;for(unsigned k=0;k<63;++k)value+=taps[k]*history[(pos+63-k)%63];
                out[used++]=int16_t(std::clamp(value,-32768.f,32767.f));
            }
            pos=(pos+1)%63;phase=(phase+1)%3;
        }
    }
};

inline bool audio_resampler_self_test(){
    auto measure=[](float frequency){
        Audio24to16 filter;int16_t in[240],out[160];double energy=0;unsigned count=0;
        for(unsigned block=0;block<12;++block){
            for(unsigned i=0;i<240;++i)in[i]=int16_t(10000*std::sin(2*3.14159265358979323846*frequency*(block*240+i)/24000));
            filter.convert(in,out);
            if(block>1)for(auto sample:out){energy+=double(sample)*sample;++count;}
        }
        return std::sqrt(energy/count);
    };
    auto pass=measure(1000),stop=measure(10000);
    return pass>6700 && pass<7400 && stop<707;
}
