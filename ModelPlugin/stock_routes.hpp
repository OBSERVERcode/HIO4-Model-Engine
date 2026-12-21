#pragma once
#include <algorithm>
#include <iterator>
#include <string_view>
#include <utility>

namespace hio4::routes {
using std::string_view;
struct Route { string_view equipment, model; unsigned owners; };
struct Parent { string_view equipment, family; };
inline constexpr Route table[] = {
#include "routes.inc"
};
inline constexpr Parent parents[] = {
#include "parents.inc"
};

inline string_view family(string_view id){
    auto it = std::lower_bound(std::begin(parents),std::end(parents),id,
        [](const Parent& p,string_view key){return p.equipment < key;});
    if(it != std::end(parents) && it->equipment == id)return it->family;
    // Derived roles and additional numbered generations can share an official
    // family pool. Never drop the role or borrow another generation's pool.
    auto split = id.rfind('_');
    if(split == id.npos || split == 0 || split+1 == id.size() ||
       (id[split-1] >= '0' && id[split-1] <= '9') ||
       id.find_first_not_of("0123456789",split+1) != id.npos)return {};
    return id.substr(0,split);
}

inline bool listed(string_view id,string_view model,unsigned owner){
    auto it = std::lower_bound(std::begin(table),std::end(table),std::pair{id,model},
        [](const Route& r,const auto& key){return std::pair{r.equipment,r.model} < key;});
    return it != std::end(table) && it->equipment == id && it->model == model &&
           (it->owners & owner) != 0;
}

inline bool allowed(string_view id,string_view model,bool sov){
    const unsigned owner = sov ? 2u : 1u;
    if(listed(id,model,owner))return true;
    auto base = family(id);
    return !base.empty() && listed(base,model,owner);
}
}
