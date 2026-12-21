// Bind only real, live model rows. Loading an existing selection uses the same
// game method with a non-row pointer and must never trigger the one-way link.
namespace bridge {
using namespace linking;
using Pick=void(*)(void*,const GameText*);
Pick pick{};
#include "initial_state.inc"
struct Designer {
    unsigned char *win{};
    const Group *defaults{};
    bool applyModel{},applyIcon{},blank{};
    pickname::Mode mode{pickname::Mode::off};
    RoleChange role{};
    RoleTitle title{};
    bool selecting{};
    RoleCommit commit{};
    InitialName initial{};
    AirName air{};
    SameRole same{};
};
pickname::Mode pickMode(string_view id);
thread_local Designer designer{};
thread_local pickname::Track track{};
void updatePickName(unsigned char *win,const linking::Group *group,string_view entity,const Pair* automatic=nullptr);
thread_local bool updating=false;
void finishRoleTitle(unsigned char *win,const char *stage);
bool fromCard(const unsigned char *panel,const GameText *name){
    const auto widgets=get<void**>(panel,0x38);
    const int used=get<int>(panel,0x50),count=get<int>(panel,0x44);
    if(!widgets || used<=0 || used>count || count>4096)return false;
    for(int i=0;i<used;++i)
        if(widgets[i] && static_cast<unsigned char*>(widgets[i])+0xb98==reinterpret_cast<const unsigned char*>(name))return true;
    return false;
}
void logEvent(const char *event,string_view id,string_view entity,string_view tex){
    trace::action(event,id,entity,tex);
    static std::atomic<unsigned> events{};
    if(events++>=16384)return;
    char line[850]{};
    auto len=[](string_view s){return int(std::min<size_t>(s.size(),235));};
    std::snprintf(line,sizeof line,"link | %s equipment=%.*s model=%.*s icon=%.*s",
      event,len(id),id.empty()?"":id.data(),len(entity),entity.empty()?"":entity.data(),
      len(tex),tex.empty()?"":tex.data());
    logLine(line);
}
void startDesign(void *control,const GameText *entity){
    trace::begin();
    designer={};
    track.clear();
    observed={};
    if(!control || !entity)return;
    auto *win=static_cast<unsigned char*>(control)-0x12198;
    auto *source=reinterpret_cast<const unsigned char*>(entity)-0x438;
    if(!owned(const_cast<unsigned char*>(source)) || !enabledPack())return;
    const auto id=equipmentId(source);
    auto group=findGroup(id);
    const auto old=currentIcon(source);
    bool eligible=group && blankBase(source);
    designer={win,group,eligible && group->model>=0,eligible && group->icon>=0,eligible};
    designer.role.begin(group,soviet);
    if(group)designer.mode=pickMode(id);
    logEvent(eligible?"base":"keep-saved",id,entity->view(),old);
    if(crossCountry && group && !eligible)
        logEvent(get<uint64_t>(source,0x38)?"source-named":"source-unnamed",id,{},{});
}
// One design can pass through several role-specific definitions. Opening a
// saved design must not count as a role change. Never keep borrowed row pointers.
const Group *currentRole(unsigned char *win,string_view id){
    if(!win || win!=designer.win || id.empty() || !designer.role.active ||
       designer.role.ownerSov!=soviet)return nullptr;
    auto *next=findGroup(id);
    if(designer.role.observe(next,soviet)){
        designer.initial.cancel();designer.air={};designer.same={};
    if(crossCountry)designer.role.icon=nullptr;
        const auto *old=designer.defaults;
        designer.title.cancel();
        designer.commit={};
        designer.defaults=next;
        designer.applyModel=designer.applyIcon=false;
        designer.mode=next?pickMode(id):pickname::Mode::off;
        observed={};
        logEvent(next?"role-change":"role-native",id,
                 designer.role.model?designer.role.model->entity:string_view{},
                 designer.role.icon?designer.role.icon->texture:string_view{});
        if(!next || !old)track.clear();
    }
    return next;
}
#include "cache.inc"
void initialName(unsigned char*,bool);
void followTitle(unsigned char*,const char*);
bool stillDefault(unsigned char*);
void onList(void *listPanel,void *variant){
    auto *win=static_cast<unsigned char*>(listPanel)-0x12190;
    if(!pick || !variant || win+0x5070!=variant)return;
    if(designer.selecting || !owned(variant) || !enabledPack())return;
    const auto idNow=equipmentId(variant);
    const auto group=currentRole(win,idNow);
    if(!group){
        if(!crossCountry || updating || win!=designer.win || idNow.empty())return;
        auto* panel=static_cast<unsigned char*>(listPanel);
        const auto list=get<Rows>(panel,0x58);
        if(!sane(list) || list.count<2)return;
        const auto first=list.data[1].text.second.view();
        if(first.empty() || stock::misplaced(idNow,first))return;
        if(!stock::inherited(idNow,first) && !stock::misplaced(idNow,panelDefault(panel).view()))return;
        // Own the key across a native redraw. This is not a linked card.
        const std::string key(first), id(idNow);
        const Group native{id,-1,-1,{}};
        const Pair preview{key,{},-1};
        struct Busy{Busy(){updating=true;}~Busy(){updating=false;}} guard;
        if(syncDefault(panel,&native,&preview))logEvent("native-default-preview",id,key,{});
        return;
    }
    const auto rows=get<Rows>(listPanel,0x58);
    if(!sane(rows))return;
    {
        observed={win,group,0};
        for(int i=1;i<rows.count;i++){
            const auto key=rows.data[i].text.second.view();
            if(stock::member(group,key)){observed.models=1;break;}
        }
    }
    if(rows.count<2)return;
    const auto id=group->id;
    if(crossCountry && designer.role.model){
        const auto* visible=defaultCard(group,rows);
        if(!visible)return;
        designer.role.model=visible;
        designer.role.icon=linked(group,visible->entity);
    }
    const bool boundDefault=!updating && syncDefault(static_cast<unsigned char*>(listPanel),
                                                       group,defaultCard(group,rows));
    if(designer.role.model){
        if(updating)return;
        if(boundDefault){
            designer.commit.pending=group;
            if(refreshing!=win)commitDefault(win,"role-default-list");
            return;
        }
        auto target=designer.role.model;
        const auto *name=designer.role.candidate(rows);
        if(!name){logEvent("role-model-wait",id,target->entity,{});return;}
        designer.selecting=true;
        pick(win+0x12198,name);
        designer.selecting=false;
        if(designer.win!=win || designer.defaults!=group || designer.role.model!=target ||
           equipmentId(variant)!=id)return;
        const auto chosen=reinterpret_cast<const GameText*>(win+0x12820)->view();
        const bool ok=chosen==target->entity;
        logEvent(ok?"role-model":"role-model-mismatch",id,chosen,{});
        if(ok){
            designer.role.model=nullptr;
            if(designer.mode!=pickname::Mode::off){
                designer.title.arm(group,target,GetTickCount64());
                finishRoleTitle(win,"role-list");
            }
        }
        return;
    }
    if(boundDefault){initialName(win,false);followTitle(win,"same-list");}
    finishRoleTitle(win,"role-list-refresh");
    auto wanted=previewPair(group,group->model);
    if(designer.blank && wanted && !get<uint64_t>(win,0x12830)){
        const auto *name=visibleModel(rows,wanted->entity);
        if(name){
            auto *panel=static_cast<unsigned char*>(listPanel);
            const auto render=reinterpret_cast<void(*)(void*,const GameText*,bool)>(image+0x1e57830);
            render(panel+0x6b0,name,true);
            if(get<unsigned char>(panel,0x1270))render(panel+0xc90,name,true);
        }
        logEvent(name?"preview-model":"preview-model-unavailable",id,wanted->entity,{});
    }
    if(!designer.applyModel)return;
    designer.applyModel=false;
    auto name=visibleModel(rows,group->cards[group->model].entity);
    if(name)pick(win+0x12198,name);
    logEvent(name?"initial-model":"initial-model-unavailable",id,
        reinterpret_cast<GameText*>(win+0x12820)->view(),{});
}
// Equivalent to the game's sprite assignment to the designer's private draft.
// The game's own string assignment manages the destination buffer.
bool copyDraft(unsigned char *win,const Sprite *src){
    if(!src || !src->texture || !src->valid || src->kind!=1 || src->text.view().empty())return false;
    auto *dst=reinterpret_cast<Sprite*>(win+0x8260);
    using Assign=GameText*(*)(GameText*,const char*,size_t);
    const auto text=src->text.view();
    reinterpret_cast<Assign>(image+0x12b670)(&dst->text,text.data(),text.size());
    dst->valid=src->valid;
    dst->kind=src->kind;
    dst->texture=src->texture;
    return dst->text.view()==text;
}
void onIcons(unsigned char *win,const match::IconRows &rows,string_view id){
    if(updating || designer.win!=win || rows.count<2)return;
    auto group=currentRole(win,id);
    if(!group)return;
    
    if(designer.same.needIcon && group==designer.same.group && stillDefault(win)){
        const auto* card=designer.same.card;
        auto current=reinterpret_cast<Sprite*>(win+0x8260)->text.view();
        if(!current.empty() && current!=".")designer.same.needIcon=false;
        else if(auto* icon=visibleIcon(rows,card);icon && copyDraft(win,icon)){
            designer.same.needIcon=false;
            logEvent("initial-icon-late",id,card->entity,card->texture);
        }
    }
    if(designer.role.icon){
        const auto *pending=designer.role.icon;
        const auto *icon=designer.role.art(rows);
        if(!icon){logEvent("role-icon-wait",group->id,{},pending->texture);return;}
        const bool ok=copyDraft(win,icon);
        if(ok)designer.role.icon=nullptr;
        logEvent(ok?"role-icon":"role-icon-mismatch",group->id,{},pending->texture);
        return;
    }
    if(!designer.applyIcon || group->icon<0)return;
    designer.applyIcon=false;
    const auto *icon=visibleIcon(rows,group->cards.data()+group->icon);
    const bool ok=copyDraft(win,icon);
    logEvent(ok?"initial-icon":"initial-icon-unavailable",id,{},ok?icon->text.view():string_view{});
}
void linkSpecial(unsigned char *win,string_view entity){
    if(win==designer.win){designer.initial.cancel();designer.air={};designer.same={};}
    if(!owned(win+0x5070) || !enabledPack())return;
    designer.title.cancel();
    designer.commit={};
    designer.role.cancel();
    designer.applyModel=designer.applyIcon=false;
    const auto id=equipmentId(win+0x5070);
    const auto *pair=linked(findGroup(id),entity);
    if(!pair){logEvent("no-link",id,entity,{});return;}
    auto rows=get<match::IconRows>(win,0x8240);
    auto *icon=visibleIcon(rows,pair);
    if(!copyDraft(win,icon)){
        logEvent("icon-unavailable",id,entity,pair->texture);
        return;
    }
    // Redraw just the 2D list and the draft preview, leaving model selection alone.
    reinterpret_cast<void(*)(void*)>(image+0x182e110)(win);
    logEvent(match::samePath(reinterpret_cast<Sprite*>(win+0x8260)->text.view(),pair->texture)?"draft":"draft-mismatch",
        id,entity,pair->texture);
}
#include "actions.inc"
void linkOrdinary(string_view entity);
#include "ordinary_default.inc"

    void sampleEdit(unsigned char *win,string_view stage) noexcept;
    void onPick(void *control,const GameText *entity){
    const auto site=reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image;
    if(!updating && state.win && control==static_cast<unsigned char*>(state.win)+0x5ad8 &&
       site!=0x1fed828 && entity && fromCard(static_cast<unsigned char*>(control)-8,entity))
        auditOrdinaryName(state.win,"before-pick");
    if(ordinaryToggle(control,entity,site) || handleCheckbox(control,entity,site))return;
    pick(control,entity);
    if(updating || !control || !entity)return;
    if(site==0x1820cbb){startDesign(control,entity);return;}
    auto *p=static_cast<unsigned char*>(control)-8;
    const bool modular=designer.win && designer.win+0x12190==p;
    const bool ordinaryPanel=state.win && static_cast<unsigned char*>(state.win)+0x5ad0==p;
    if(ordinaryPanel && site==0x1fed828){state.clear();return;}
    if((!modular && !ordinaryPanel) || !fromCard(p,entity))return;
    const auto value=entity->view();
    if(value!=reinterpret_cast<GameText*>(p+0x690)->view())return;
    struct Busy{Busy(){updating=true;}~Busy(){updating=false;}} busy;
    if(modular){
        auto *win=designer.win;
        const auto *group=designer.defaults;
        // Keep a stable key across the native icon redraw. Manual or foreign models never match.
        string_view card{};
        if(group && designer.mode!=pickname::Mode::off)
            for(const auto &candidate:group->cards)if(candidate.entity==value){card=candidate.entity;break;}
        
        trace::action("pick",equipmentId(win+0x5070),value);
        sampleEdit(win,"before-link");
    linkSpecial(win,value);
        if(!card.empty())updatePickName(win,group,card);
        sampleEdit(win,"after-link");
    }
    else linkOrdinary(value);
}
// Preview controls only. Never copy a preview into the selected Sprite or model string.
using Redraw=void(*)(unsigned char*);
Redraw nativeRedraw{};
void redraw(unsigned char *win){
    guardTitle(win);
    auto* pendingAir=beforeAirRefresh(win);
    {
        struct Restore {IconSession prior{drawing};~Restore(){drawing=prior;}} restore;
        drawing={};
        if(win && enabledPack() && owned(win+0x5070)){
            auto *g=findGroup(equipmentId(win+0x5070));
            drawing={win,g,(g && observed.win==win && observed.group==g)?observed.models:-1};
        }
        
        trace::Batch batch("icons",win && trace::active?equipmentId(win+0x5070):string_view{});
        sampleEdit(win,"before-icons");
        nativeRedraw(win);
        if(win && trace::active)trace::iconList(batch,get<match::IconRows>(win,0x8240));
        sampleEdit(win,"after-icons");
    }
    afterAirRefresh(win,pendingAir);
    followTitle(win,"same-redraw");
    finishRoleTitle(win,"role-redraw");
    const auto *g=designer.defaults;
    if(!win || updating || win!=designer.win || !designer.blank || !g || g->icon> -2)return;
    if(get<int>(win,0x13458)<=0 || !owned(win+0x5070) || equipmentId(win+0x5070)!=g->id || !enabledPack())return;
    const auto *current=reinterpret_cast<const Sprite*>(win+0x8260);
    if(current->valid && !current->text.view().empty() && current->text.view()!=".")return;
    const auto *icon=visibleIcon(get<match::IconRows>(win,0x8240),previewPair(g,g->icon));
    auto *control=get<void*>(win,0x104a8);
    if(!icon || !control){ logEvent("preview-icon-unavailable",g->id,{},{});return; }
    GameText fallback{};
    api.make(&fallback,"GFX_default",11);
    reinterpret_cast<bool(*)(void*,const Sprite*,GameText*,int)>(image+0xb9c320)(control,icon,&fallback,0);
    logEvent("preview-icon",g->id,{},icon->text.view());
}
// Opt in only when the technology detail has a 3D slot and an explicit override.
using Detail=void(*)(unsigned char*,const int*,void*,void*);
Detail nativeDetail{};
void detail(unsigned char *panel,const int *owner,void *def,void *tech){
    
    trace::Context area("research-query");
    nativeDetail(panel,owner,def,tech);
    if(trace::active && panel && def && tech){
        const auto code=definitionId(def);
        trace::stage("research","detail",code);
        if(!code.empty() && code.size()<241){
            try{
                const auto title=localized(std::string(code).c_str());
                trace::stage("research","lookup",code,{},{},code,title);
            }catch(...){}
        }
    }
    if(!panel || !owner || !dualOwner(*owner) || !def || !tech || !enabledPack())return;
    const auto id=definitionId(def);
    const auto *v=viewFor(id);
    const auto *g=findGroup(id);
    if(crossCountry && id.find("mechanized_equipment_")!=string_view::npos){
        const bool slot=get<int>(panel,0x12bc)>0 && get<void*>(panel,0x12b0);
        logEvent(slot?"tech-slot":"tech-no-slot",id,{},g?"registered":"native");
    }
    if(!g || !v || v->researchModel<0 || v->researchModel>=int(g->cards.size()) ||
       get<int>(panel,0x12bc)<=0 || !get<void*>(panel,0x12b0))return;
    auto entity=g->cards[v->researchModel].entity;
    TextPair tmp{};
    api.make(&tmp.first,entity.data(),entity.size());
    reinterpret_cast<void(*)(void*,const GameText*,bool)>(image+0x1e57830)(panel+0x12d0,&tmp.first,true);
    api.release(&tmp);
    trace::stage("research","model-preview",id,entity);
    logEvent("research-model",id,entity,{});
}
#include "draft_name.inc"
bool installViews(){
    { // Designer icon filtering also needs the normal redraw scope.
        auto *fn=reinterpret_cast<void*>(image+0x182e110);
        void *old{};
        if(std::memcmp(fn,"\x48\x89\x5c\x24\x18\x55\x56\x57",8) ||
           MH_CreateHook(fn,reinterpret_cast<void*>(&redraw),&old)!=MH_OK)return false;
        nativeRedraw=reinterpret_cast<Redraw>(old);
        if(MH_EnableHook(fn)!=MH_OK)return false;
    }
    if(hasStageTable() || std::any_of(std::begin(views),std::end(views),[](const linking::View &v){return v.researchModel>=0;})){
        auto *fn=reinterpret_cast<void*>(image+0x1f81bc0);
        void *old{};
        if(std::memcmp(fn,"\x48\x8b\xc4\x4c\x89\x48\x20\x4c",8) ||
           MH_CreateHook(fn,reinterpret_cast<void*>(&detail),&old)!=MH_OK)return false;
        nativeDetail=reinterpret_cast<Detail>(old);
        if(MH_EnableHook(fn)!=MH_OK)return false;
    }
    return true;
}
bool install(){
    void *trampoline{};
    auto *fn=reinterpret_cast<void*>(image+0x1e5eeb0);
    if(MH_CreateHook(fn,reinterpret_cast<void*>(&onPick),&trampoline)!=MH_OK)return false;
    pick=reinterpret_cast<Pick>(trampoline);
    return MH_EnableHook(fn)==MH_OK;
}
}
