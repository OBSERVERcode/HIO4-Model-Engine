#pragma once
#include "linking.hpp"
namespace hio4::linking {
// Keep only pointers to the immutable registration table. Both UI lists are
// rebuilt by the game and can arrive in either order (or be empty temporarily).
struct RoleChange {
    const Group *last{};
    bool ownerSov{},active{};
    const Pair *model{},*icon{};
    void begin(const Group *initial,bool sov) {
        *this={initial,sov,true,nullptr,nullptr};
    }
    void cancel(){model=nullptr;icon=nullptr;}
    bool observe(const Group *next,bool sov) {
        if(!active || ownerSov!=sov || (next && next->sov!=sov) || next==last)return false;
        last=next;
        cancel();
        if(!next || next->cards.empty())return true;
        auto at=[&](int n)->const Pair*{
            return n>=0 && n<int(next->cards.size()) ? &next->cards[n] : nullptr;
        };
        // Changing role is an explicit action, unlike previewing an unopened card.
        model=at(next->model);
        if(!model)model=previewPair(next,next->model);
        if(!model)model=&next->cards.front();
        icon=at(next->icon);
        if(!icon)icon=previewPair(next,next->icon);
        if(!icon && next->autoLink)icon=linked(next,model->entity);
        if(icon && icon->texture.empty())icon=nullptr;
        return true;
    }
    const GameText *candidate(const upgrade::Rows &rows) const {
        return model ? visibleModel(rows,model->entity) : nullptr;
    }
    const Sprite *art(const match::IconRows &rows) const {
        return icon ? visibleIcon(rows,icon) : nullptr;
    }
};
}
