#pragma once
#include "upgrade.hpp"
#include "match.hpp"
namespace hio4::linking {
struct Pair { string_view entity,texture; int linked; };
struct Group { string_view id; int model,icon; std::vector<Pair> cards; int fallback=-1; bool autoLink=true; bool sov=false; };
inline const Group groups[]={
#include "link_sets.inc"
};
struct View { string_view id; int title,prodIcon,researchModel,namePolicy; bool sov=false; };
inline constexpr View views[]={
#include "stage_options.inc"
    {"",0,-1,-1,-1}};
inline const View *viewFor(string_view id){
    if(ab::active)return ab::view(id);
    if(!id.empty())for(auto &v:views)if(v.sov==soviet && v.id==id)return &v;
    return nullptr;
}
inline bool blank(uint64_t nameLength,bool parent,string_view model,string_view icon){
    return !nameLength && !parent && model.empty() && (icon.empty() || icon==".");
}
inline const Pair *previewPair(const Group *group,int code){
    if(!group || code> -2 || code< -1-int(group->cards.size()))return nullptr;
    return group->cards.data()+(-2-code);
}
inline const Group *findGroup(string_view id){
    if(ab::active)return ab::group(id);
    for(auto &v:groups)if(v.sov==soviet && v.id==id)return &v;
    return {};
}
inline const Pair *linked(const Group *group,string_view entity){
    if(group && !entity.empty())for(auto &p:group->cards)
        if(p.entity==entity && p.linked>=0 && p.linked<int(group->cards.size()))return group->cards.data()+p.linked;
    return nullptr;
}
// Empty means the equipment definition supplies its production image. The
// "." sprite has a different meaning: it asks the icon database to pick a card.
// Mirror the empty native Sprite constructor: invalid, kind 1, empty SSO, null DDS.
inline const Sprite productionDefault=[](){
    Sprite s{};
    s.kind=1;
    return s;
}();
inline bool usesProductionImage(const Sprite &source){
    return !source.valid && !source.text.length && !source.texture;
}
// nullptr delegates the complete draw to the original production/upgrade painter.
inline const Sprite *previewOverride(const Sprite &source,const Sprite *chosen){
    if(chosen)return chosen;
    return usesProductionImage(source)?nullptr:&productionDefault;
}
inline const Sprite *saveImage(const Sprite &source,const Sprite *chosen){
    if(chosen)return chosen;
    return usesProductionImage(source)?&source:&productionDefault;
}
struct ResearchPreset {string_view id,name; upgrade::Card card;};
inline constexpr ResearchPreset researchPresets[]={
#include "research_presets.inc"
};
inline const upgrade::Card *presetFor(string_view id,string_view name,string_view model,string_view sprite){
    if(id.empty())return nullptr;
    for(const auto &p:researchPresets)if(p.id==id && p.name==name)return &p.card;
    for(const auto &p:researchPresets)if(p.id==id && p.card.entity==model)return &p.card;
    for(const auto &p:researchPresets)if(p.id==id && p.card.texture==sprite)return &p.card;
    return nullptr;
}
inline bool isPreset(const upgrade::Card *card,string_view id){
    if(card)for(const auto &p:researchPresets)if(p.id==id && card==&p.card)return true;
    return false;
}
inline int spriteKind(const upgrade::Card *card){
    return card && string_view(card->texture).starts_with("GFX_")?0:1;
}
// The same window is refreshed repeatedly while it edits one variant.
struct OrdinaryWindow {
    void *win{},*variant{};
    const upgrade::Set *pack{};
    const upgrade::Card *pending{};
    uint64_t pendingToken{};
    bool picked{},resetRequested{};
    void bind(void *window,void *source,const upgrade::Set *group,uint64_t token){
        if(!window || !source || !group || win!=window || variant!=source ||
           pack!=group || pendingToken!=token)*this={window,source,group,nullptr,token,false,false};
    }
    void clear(){picked=resetRequested=false;pending=nullptr;}
    void select(const upgrade::Card *card){pending=card;picked=true;resetRequested=false;}
    void resetIcon(const upgrade::Card *preset){pending=preset;picked=true;resetRequested=true;}
    const upgrade::Card *saveTarget(const upgrade::Card *mapped)const{return resetRequested?pending:mapped;}
    bool matches(void *window,void *source,uint64_t token)const{
        return picked && pack && win==window && variant==source && token==pendingToken;
    }
};
inline const upgrade::Card *ordinaryTarget(const upgrade::Set &pack,const Group *g,string_view model){
    if(!g || g->id!=pack.equipment || !g->autoLink)return nullptr;
    auto *wanted=linked(g,model);
    if(!wanted && g->fallback>=0 && g->fallback<int(g->cards.size()))wanted=g->cards.data()+g->fallback;
    if(wanted)for(const auto &card:pack.cards)
        if(match::samePath(card.texture,wanted->texture))return &card;
    return nullptr;
}
inline bool allowDefault(string_view oldModel,string_view oldIcon,bool hasParent){
    return !hasParent && oldModel.empty() && oldIcon.empty();
}
inline const GameText *visibleModel(const upgrade::Rows &rows,string_view entity){
    if(!upgrade::sane(rows) || entity.empty())return nullptr;
    for(int i=1;i<rows.count;++i)
        if(rows.data[i].text.second.view()==entity)return &rows.data[i].text.second;
    return nullptr;
}
inline const Sprite *visibleIcon(const match::IconRows &rows,const Pair *p){
    return p?match::choose(rows,rows.data,p->texture):nullptr;
}
}
