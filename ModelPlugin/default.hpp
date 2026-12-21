#pragma once
namespace hio4::linking {
inline const Pair* defaultCard(const Group* group,const upgrade::Rows& rows){
    if(!group || group->sov!=soviet || !upgrade::sane(rows) || rows.count<2)return nullptr;
    const auto first=rows.data[1].text.second.view();
    if(!first.empty() && ab::automatic(first))for(const auto& card:group->cards)
        if(card.entity==first)return &card;
    return nullptr;
}
template<class Assign>
inline bool bindPreview(GameText& dst,const Pair& first,Assign assign){
    if(dst.view()!=first.entity)assign(&dst,first.entity.data(),first.entity.size());
    return dst.view()==first.entity;
}
inline bool defaultClick(uintptr_t site,const GameText* input,const upgrade::Rows& rows){
    if(!input || !upgrade::sane(rows) || rows.count<2)return false;
    return (site==0x1e5fcb7 && !input->length) ||
           (rows.count>2 && input==&rows.data[1].text.second);
}
}
