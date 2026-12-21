#pragma once
#include "labels.hpp"
#include <algorithm>
#include <cstddef>
namespace upgrade {
using namespace hio4;
constexpr uintptr_t openSite=0x1fed7b4, updateSite=0x1fed0d4, showSite=0x1feecbf;
constexpr bool upgradeCheck(uintptr_t caller) {
    return caller==openSite || caller==updateSite || caller==showSite;
}
constexpr bool upgradeList(uintptr_t caller) {
    return caller==0x1fed8d2 || caller==0x1fed194;
}
// Only the ordinary window's own UI checks. The native picker is valid even
// when there is no country-specific import. Model lists are scoped separately.
inline bool pickerEntry(uintptr_t caller,string_view equipment,bool active){
    return active && upgradeCheck(caller) && !equipment.empty();
}
// The first item is the native "Use default model" row. Never overwrite it.
struct Row { TextPair text; int64_t priority; };
struct Rows { Row *data; int capacity, count; void *allocator; };
static_assert(sizeof(Row)==0x48 && sizeof(Rows)==24 && offsetof(Rows,count)==12);
// Model picker rows use five fractional digits (the default sentinel is -1).
// The export records hundredths. Icon pool signatures have separate units.
constexpr int64_t pickerPriority(int64_t hundredths){return hundredths*1000;}
struct Card { const char *entity; int hundredths; const char *texture; };
struct Set { string_view equipment,family; std::vector<Card> cards; bool sov; };
inline const Set sets[]={
#include "upgrade_sets.inc"
};
inline const Set *lookup(string_view id){
    if(ab::active)return ab::ordinary(id);
    for(auto &s:sets) if(s.sov==soviet && s.equipment==id) return &s;
    return nullptr;
}
// Variant and sub-unit context are distinct. A support vehicle can have
// no matching sub-unit in production. Read the actual design's type.
inline string_view definitionId(const void* def) noexcept {
    return def ? reinterpret_cast<const GameText*>(static_cast<const unsigned char*>(def)+0x18)->view() : string_view{};
}
inline string_view equipmentId(const void* variant) noexcept {
    if(!variant) return {};
    const unsigned char *definition=nullptr;
    std::memcpy(&definition,static_cast<const unsigned char*>(variant)+0x3f8,sizeof definition);
    if(!definition) return {};
    return definitionId(definition);
}
inline string_view savedEntity(const void* variant) noexcept {
    return variant ? reinterpret_cast<const GameText*>(
        static_cast<const unsigned char*>(variant)+0x438)->view() : string_view{};
}
inline bool sane(const Rows &r){
    return r.count>=1 && r.count<=r.capacity && r.capacity<=65536 && r.data && r.allocator &&
           !r.data[0].text.second.length;
}
using MakeText=void (*)(GameText*,const char*,size_t);
using Append=Row* (*)(Rows*,Row*);
struct Api { MakeText make; Append append; Translate translate; Release release; };
inline int supplement(const Api &api, Rows &r, const Set &s){
    if(crossCountry)return 0;
    if (!sane(r)) return 0;
    // The test mod supplies localized keys in both supported languages.
    // Missing keys disable the supplement as a group when the pack isn't active.
    for(const Card &card:s.cards){
        auto key=keyFor(card.entity);
        if(key.empty()) return 0;
        char id[241]{};
        std::memcpy(id,key.data(),key.size());
        TextPair tmp{};
        api.translate(&tmp.first,id,nullptr,0);
        const auto text=tmp.first.view();
        bool found=!text.empty() && text!=key && !text.starts_with("$") &&
                   text.find(key)==string_view::npos;
        api.release(&tmp);
        if(!found) return 0;
    }
    int added=0;
    for(const Card &card:s.cards){
        bool exists=false;
        for(int i=1;i<r.count;++i)
            if(r.data[i].text.second.view()==card.entity){exists=true;break;}
        if(exists) continue;
        // The game's append moves both strings. No cross-CRT string ownership.
        Row row{};
        api.make(&row.text.second,card.entity,std::strlen(card.entity));
        row.priority=pickerPriority(card.hundredths);
        const int before=r.count;
        api.append(&r,&row);
        if(r.count!=before+1 || !sane(r)) break;
        ++added;
        // Preserve the relative order of every native row.
        for(int i=before;i>1 && r.data[i-1].priority<r.data[i].priority;--i)
            std::swap(r.data[i],r.data[i-1]);
    }
    return added;
}
}
