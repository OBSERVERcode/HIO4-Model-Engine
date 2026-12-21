#pragma once
#include "default.hpp"
namespace hio4::linking {
// Empty selection means checked. The separate preview entity must stay nonempty.
inline const GameText* toggle(const GameText* input,const GameText& selected,const upgrade::Rows& rows){
    return selected.length ? input : &rows.data[1].text.second;
}
inline bool defaultMatches(const Pair& card,const GameText& selected,const GameText& preview,bool checked){
    return checked ? !selected.length && preview.view()==card.entity : selected.view()==card.entity;
}
struct RoleCommit {
    const Group* pending{};
    const Group* take(const Group* current,const Pair* model){
        auto* g=pending;
        pending=nullptr;
        return model && current==g ? g : nullptr;
    }
};
}
