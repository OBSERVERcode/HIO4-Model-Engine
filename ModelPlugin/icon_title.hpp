#pragma once
#include "linking.hpp"

namespace hio4::icontitle {
// One gallery per equipment and country. The export is ordered by descending
// weight, so shared textures have the same canonical owner as the icon filter.
inline string_view keyForRow(const linking::Group *group,const match::IconRow &row){
    if(!group || group->sov!=soviet || row.weight==match::special ||
       !row.icon.valid || row.icon.kind!=1 || !row.icon.texture)return {};
    const auto path=row.icon.text.view();
    for(const auto &card:group->cards)
        if(match::samePath(path,card.texture))return keyFor(card.entity);
    return {};
}
inline bool inList(const match::IconRows &list,const match::IconRow *row){
    if(!row || !list.data || list.count<1 || list.count>list.capacity || list.count>4096)return false;
    const auto pos=reinterpret_cast<uintptr_t>(row)-reinterpret_cast<uintptr_t>(list.data);
    return pos%sizeof(*row)==0 && pos/sizeof(*row)<size_t(list.count);
}
// The caller borrows the translated title only until draw returns. The
// native row retains the original sprite, click binding, title and weight.
template<class Callback>
bool withTitle(const Ui &api,const match::IconRow &row,string_view key,Callback draw){
    if(key.empty() || key.size()>240 || !api.translate || !api.release)return false;
    char name[241]{};
    std::memcpy(name,key.data(),key.size());
    TextPair pair{};
    api.translate(&pair.first,name,nullptr,0);
    struct Guard{const Ui &api; TextPair &pair; ~Guard(){api.release(&pair);}}guard{api,pair};
    const auto value=pair.first.view();
    if(value.empty() || value.find(key)!=string_view::npos ||
       value.find_first_not_of(" \t\r\n")==string_view::npos ||
       (value.starts_with("$") && value.ends_with("$")))return false;
    match::IconRow view=row;
    view.title=pair.first;
    draw(view);
    return true;
}
}
