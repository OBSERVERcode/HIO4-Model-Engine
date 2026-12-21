#pragma once
#include "labels.hpp"
#include <cstddef>
#include <algorithm>
namespace hio4 {
struct Sprite {
    unsigned char valid{};
    unsigned char padding[3]{};
    int kind{};
    GameText text;
    void *texture{};
};
static_assert(sizeof(Sprite)==0x30 && offsetof(Sprite,text)==8 && offsetof(Sprite,texture)==0x28);
namespace match {
constexpr int64_t special=-100000;
struct IconRow { int64_t weight; GameText title; Sprite icon; };
static_assert(sizeof(IconRow)==0x58 && offsetof(IconRow,icon)==0x28);
struct IconRows {const IconRow *data;int capacity,count;};
struct Target {string_view id,path; bool sov=false;};
inline constexpr Target targets[]={
#include "match_targets.inc"
    {"~",""}};
inline string_view targetFor(string_view id){
    if(ab::active)return ab::target(id);
    for(auto &v:targets)if(v.sov==soviet && v.id==id)return v.path;
    return {};
}
inline bool samePath(string_view x,string_view y){
    auto norm=[](char c){return c=='\\' ? '/' : (c>='A' && c<='Z' ? char(c+32) : c);};
    return !x.empty() && x.size()==y.size() &&
        std::equal(x.begin(),x.end(),y.begin(),[&](char a,char b){return norm(a)==norm(b);});
}
// Borrow only a visible candidate in this designer. The native widget copies
// the supplied Sprite during the call, so no reference survives a refresh.
inline const Sprite *choose(const IconRows &list,const IconRow *row,string_view path){
    if(!row || row!=list.data || row->weight!=special || path.empty() ||
       list.count<2 || list.count>list.capacity || list.count>4096)return nullptr;
    for(int i=1;i<list.count;++i){
        auto &candidate=list.data[i];
        if(candidate.weight!=special && candidate.icon.valid && candidate.icon.kind==1 && candidate.icon.texture &&
           samePath(candidate.icon.text.view(),path))return &candidate.icon;
    }
    return nullptr;
}
}
}
