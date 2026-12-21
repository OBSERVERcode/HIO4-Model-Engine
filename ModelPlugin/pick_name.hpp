#pragma once
#include "draft_name.hpp"
#include <cstdint>
#include <cstring>
#include <array>
#include <sstream>
#include <windows.h>
namespace hio4::pickname {
using std::string_view;
enum class Mode { off, protect, replace };
// Read all settings from one snapshot at designer entry. Only explicit off permits overwrites.
inline Mode policy(const std::string &config,string_view id,bool compiled){
    std::istringstream main(config),follow(config),protect(config),allFollow(config),allProtect(config);
    if(!draftname::enabled(main,id,compiled))return Mode::off;
    const bool followDefault=draftname::setting(allFollow,"follow.*",false).value_or(false);
    if(!draftname::enabled(follow,"follow."+std::string(id),followDefault))return Mode::off;
    const bool protectDefault=draftname::setting(allProtect,"protect.*",true).value_or(true);
    return draftname::setting(protect,"protect."+std::string(id),protectDefault).value_or(true)
        ? Mode::protect : Mode::replace;
}
// Local comparison only. Never copy custom player names to a log or to the game.
struct Expected {
    std::array<uint32_t,96> values{};
    size_t size{};
    bool decode(string_view text) noexcept {
        size=0;
        if(text.empty() || text.size()>384)return false;
        wchar_t utf16[192]{};
        const int n=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,text.data(),int(text.size()),utf16,192);
        if(n<=0)return false;
        for(int i=0;i<n;++i){
            if(size==values.size())return false;
            uint32_t cp=utf16[i];
            if(cp>=0xd800 && cp<=0xdbff){
                if(++i>=n || utf16[i]<0xdc00 || utf16[i]>0xdfff)return false;
                cp=0x10000+((cp-0xd800)<<10)+(utf16[i]-0xdc00);
            }
            if(cp<32 || (cp>=0xd800 && cp<=0xdfff))return false;
            values[size++]=cp;
        }
        return true;
    }
};
// Read-only representation of the current text in the supported game's edit control.
// The game's existing setter remains the only writer.
struct EditText {
    unsigned char storage[16];
    uint64_t length,capacity;
};
static_assert(sizeof(EditText)==32 && sizeof(void*)==8);
inline bool sane(const EditText &actual) noexcept {
    if(actual.capacity<3 || actual.capacity<actual.length || actual.capacity>65535)return false;
    if(actual.capacity==3)return true;
    const void *ptr{};
    std::memcpy(&ptr,actual.storage,sizeof ptr);
    return ptr && reinterpret_cast<uintptr_t>(ptr)%alignof(uint32_t)==0;
}
inline string_view withoutTag(string_view label) noexcept {
    label=draftname::trim(label);
    if(!label.starts_with("["))return label;
    const auto end=label.find(']');
    if(end==string_view::npos)return {};
    return draftname::trim(label.substr(end+1));
}
inline bool matches(const EditText &actual,const Expected &expected) noexcept {
    if(!expected.size || expected.size!=actual.length || actual.capacity<3 ||
       actual.capacity<actual.length || actual.capacity>65535)return false;
    const void *data=actual.storage;
    if(actual.capacity>3){
        std::memcpy(&data,actual.storage,sizeof data);
        if(!data || reinterpret_cast<uintptr_t>(data)%alignof(uint32_t))return false;
    }
    return std::memcmp(data,expected.values.data(),expected.size*sizeof(uint32_t))==0;
}
struct Track {
    const void *box{};
    Expected last{};
    void clear() noexcept {box=nullptr;last={};}
    bool capture(const void *control,const EditText &actual) noexcept {
        clear();
        if(!control || !sane(actual) || actual.length>last.values.size())return false;
        const void *src=actual.storage;
        if(actual.capacity>3)std::memcpy(&src,actual.storage,sizeof src);
        last.size=actual.length;
        std::memcpy(last.values.data(),src,last.size*sizeof(uint32_t));
        box=control;
        return true;
    }
    bool begin(const void *control,const EditText &now,string_view value) noexcept {
        clear();
        if(!control || !last.decode(value) || !matches(now,last))return false;
        box=control;
        return true;
    }
    bool canChange(const void *control,const EditText &now) noexcept {
        if(box && box==control && (matches(now,last) || (!last.size && !now.length && sane(now))))return true;
        clear();
        return false;
    }
    bool confirm(const EditText &now,const Expected &next) noexcept {
        if(!box || !matches(now,next)){clear();return false;}
        last=next;
        return true;
    }
};
}
