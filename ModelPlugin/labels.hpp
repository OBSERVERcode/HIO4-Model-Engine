#pragma once
#include <vector>
#include <cstdint>
#include <cstring>
#include <string_view>

namespace hio4 {
using std::string_view;
inline thread_local bool soviet=false;
    
}
namespace upgrade {struct Set;}
namespace hio4 {
namespace linking {struct Group;struct View;}
namespace ab {
struct Profile;
extern thread_local const Profile *active;
const upgrade::Set *ordinary(string_view);
const linking::Group *group(string_view);
const linking::View *view(string_view);
string_view baseOf(string_view);
string_view target(string_view);
int weight(string_view);
    bool automatic(string_view);
bool signature(string_view,int64_t);
}
inline thread_local const char* crossCountry=nullptr;
inline const char* country(){return crossCountry?crossCountry:soviet?"SOV":"USA";}
// 1.20.2 uses a 32-byte string object. Never cross CRTs with std::string.
struct GameText {
    union { char small[16]{}; const char *external; };
    uint64_t length=0, capacity=15;
    string_view view() const noexcept {
        if (!length || length>capacity || length>8192) return {};
        const char* text=capacity<=15 ? small : external;
        return text ? string_view(text,length) : string_view{};
    }
};
static_assert(sizeof(GameText)==32 && sizeof(void*)==8);
struct TextPair { GameText first,second; };
using Draw = void (*)(void*,const GameText*,const GameText*,const void*);
using Translate = GameText* (*)(GameText*,const char*,void*,int);
using Release = void (*)(TextPair*);
struct Ui { Draw draw; Translate translate; Release release; };
enum class Result { untouched, fallback, localized };

inline string_view keyFor(string_view id) noexcept {
    if(id.empty() || id.size()>240) return {};
    for(unsigned char c:id)
        if(!(c=='_' || (c>='a'&&c<='z') || (c>='A'&&c<='Z') || (c>='0'&&c<='9'))) return {};
    if(id.starts_with("H4M_") && id.ends_with("_entity") && id.size()>11)
        return id.substr(4,id.size()-11);
    // Studio 4.3 technical_stem + "_entity". Avoid ordinary game entities.
    if(!id.ends_with("_entity") || string_view("TASVIH").find(id[0])==string_view::npos) return {};
    size_t i=1;
    while(i<id.size() && id[i]>='0' && id[i]<='9') ++i;
    if(i<2 || i>=id.size() || id[i]!='_') return {};
    int fields=0;
    for(char c:id) fields+=c=='_';
    return fields>=5 ? id : string_view{};
}

inline Result render(const Ui& ui,void* item,const GameText* original,
                     const GameText* model,const void* weight) {
    auto key=model ? keyFor(model->view()) : string_view{};
    if(key.empty()){
        ui.draw(item,original,model,weight);
        return Result::untouched;
    }
    char name[241]{};
    std::memcpy(name,key.data(),key.size());
    TextPair tmp{};
    ui.translate(&tmp.first,name,nullptr,0);
    struct Guard { const Ui& ui; TextPair& t; ~Guard(){ui.release(&t);} } guard{ui,tmp};
    auto text=tmp.first.view();
    bool valid=!text.empty() && text!=key && !(text.starts_with("$") && text.ends_with("$"))
               && text!=model->view() && text.find_first_not_of(" \r\n\t")!=string_view::npos;
    ui.draw(item,valid ? &tmp.first : original,model,weight);
    return valid ? Result::localized : Result::fallback;
}
}
