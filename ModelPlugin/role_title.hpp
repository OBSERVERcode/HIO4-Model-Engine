#pragma once
#include "linking.hpp"
namespace hio4::linking {
// State expires without firing a background callback. Only native designer
// refreshes with the same window and selected card may complete the action.
struct RoleTitle {
    const Group *group{};
    const Pair *card{};
    uint64_t started{};
    unsigned attempts{};
    bool writing{};
    void cancel(){*this={};}
    void arm(const Group *g,const Pair *p,uint64_t now){
        *this={g,p,now,0,false};
    }
    bool ready(const Group *g,string_view equipment,string_view entity,uint64_t now){
        if(!card || writing)return false;
        if(!group || g!=group || g->id!=equipment || now-started>600 || attempts>=8){
            cancel();return false;
        }
        if(entity!=card->entity)return false;
        ++attempts;
        return true;
    }
};
}
