#pragma once
#include <filesystem>
#include <vector>
#include <fstream>
#include <array>
#include <cstdint>
#include <algorithm>
namespace previews {
constexpr unsigned width=110,height=44;
using Pixels=std::array<uint32_t,width*height>;
inline bool thumbnail(const std::filesystem::path &path,Pixels &out){
    std::ifstream in(path,std::ios::binary);
    uint32_t h[32]{};
    if(!in.read(reinterpret_cast<char*>(h),128) || h[0]!=0x20534444 || h[1]!=124 ||
       h[21]!=0 || h[22]!=32 || (h[23]!=0xff0000 && h[23]!=0xff)) return false;
    unsigned w=h[4],y=h[3];
    if(!w || !y || w>4096 || y>4096)return false;
    std::vector<uint32_t> raw(size_t(w)*y);
    if(!in.read(reinterpret_cast<char*>(raw.data()),raw.size()*4))return false;
    unsigned dw=std::min(width,height*w/y),dh=std::min(height,width*y/w);
    if(!dw||!dh)return false;
    out.fill(0xff263238);
    for(unsigned a=0;a<dh;++a)for(unsigned b=0;b<dw;++b){
        auto pixel=raw[(a*y/dh)*w+b*w/dw];
        auto alpha=h[26]?pixel>>24:255;
        auto mix=[&](unsigned shift,unsigned bg){return (((pixel>>shift)&255)*alpha+bg*(255-alpha))/255;};
        auto rgb=(mix(h[23]==255?0:16,38)<<16)|(mix(8,50)<<8)|mix(h[23]==255?16:0,56);
        out[(a+(height-dh)/2)*width+b+(width-dw)/2]=0xff000000|rgb;
    }
    return true;
}
}
