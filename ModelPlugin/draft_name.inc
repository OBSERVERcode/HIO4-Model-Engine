void setDraftText(unsigned char *box,const GameText &text){
    reinterpret_cast<void(*)(void*,const GameText*)>(image+0x237a4d0)(box+0x80,&text);
}
pickname::Mode pickMode(string_view id){
    const auto *v=viewFor(id);
    if(!v || v->namePolicy<0)return pickname::Mode::off;
    if(ab::active)return pickname::policy(ab::active->namesFor(id),id,v->namePolicy==1);
    return pickname::Mode::off;
}
constexpr unsigned nameSampleLimit=8192;
void refreshBox(unsigned char* box){
    reinterpret_cast<void(*)(void*)>(image+0x237cab0)(box);
}
#include "pick_name.inc"
// v013 diagnostic adapter input only. Only the editor probes above AfterRole are compiled.
bool accessible(const void *p,size_t bytes){
    MEMORY_BASIC_INFORMATION m{};
    if(!p || !bytes || !VirtualQuery(p,&m,sizeof m) || m.State!=MEM_COMMIT ||
       (m.Protect&(PAGE_NOACCESS|PAGE_GUARD)))return false;
    const auto offset=reinterpret_cast<uintptr_t>(p)-reinterpret_cast<uintptr_t>(m.BaseAddress);
    return offset<m.RegionSize && bytes<=m.RegionSize-offset;
}
bool readableEdit(const pickname::EditText &text){
    if(!pickname::sane(text) || !text.length || text.length>384)return false;
    if(text.capacity==3)return true;
    const void *ptr{};
    std::memcpy(&ptr,text.storage,sizeof ptr);
    return accessible(ptr,size_t(text.length)*4);
}

void sampleEdit(unsigned char *win,string_view stage) noexcept {
    if(!trace::active || !win || win!=designer.win || !designer.defaults)return;
    auto *box=get<unsigned char*>(win,0x10460);
    if(!accessible(box,0xd0))return;
    auto v=editValue(box);
    if(!v.length || readableEdit(v))trace::edit(stage,equipmentId(win+0x5070),v);
}
    
#include "initial_name.inc"
// Only revisit a role-triggered choice while the game is rebuilding its
// editor. Never retain a pointer to a string owned by a recycled list.
void finishRoleTitle(unsigned char *win,const char *stage){
    auto &task=designer.title;
    if(!win || win!=designer.win || updating || !task.card || task.writing ||
       designer.selecting || designer.mode==pickname::Mode::off)return;
    const auto *group=designer.defaults;
    if(!group || !owned(win+0x5070) || group->sov!=soviet)return;
    if(!task.ready(group,equipmentId(win+0x5070),
                   reinterpret_cast<const GameText*>(win+0x12820)->view(),GetTickCount64()))return;
    const auto *card=task.card;
    task.writing=true;
    updatePickName(win,group,card->entity,card);
    if(designer.win==win && task.card==card && task.group==group){
        task.writing=false;
        if(designer.air.card==card)task.cancel();
        logEvent(stage,group->id,card->entity,{});
    }
}
// Seed the tracker only from an independently verified blank draft.
using Prefill=uintptr_t(*)(unsigned char*);
Prefill nativePrefill{};
bool useDraftName(const linking::View &){return false;
}
void applyDraftName(unsigned char *win){
    if(crossCountry){initialName(win,true);return;}
    if(!win || designer.win!=win || !designer.defaults || !designer.blank || updating)return;
    if(!owned(win+0x5070))return;
    const auto id=designer.defaults->id;
    const auto *v=viewFor(id);
    if(!v || v->namePolicy<0 || !owned(win+0x5070) || equipmentId(win+0x5070)!=id || !enabledPack())return;
    if(!useDraftName(*v)){logEvent("name-native",id,{},{});return;}
    auto *box=get<unsigned char*>(win,0x10460);
    if(!box)return;
    const auto key=std::string("H4_DESIGN_")+country()+"_"+std::string(id);
    TextPair text{};
    api.translate(&text.first,key.c_str(),nullptr,0);
    struct Guard {TextPair *t; ~Guard(){api.release(t);}} guard{&text};
    if(!draftname::valid(text.first.view(),key)){logEvent("name-missing",id,{},{});return;}
    // The same native setter used by all three built-in name generators.
    setDraftText(box,text.first);
    if(designer.mode!=pickname::Mode::off && designer.win==win && get<unsigned char*>(win,0x10460)==box){
        const bool ok=track.begin(box,editValue(box),text.first.view());
        nameResult(ok?"armed":"prefill-mismatch",id,key,ok?text.first.view():string_view{});
    }
    logEvent("name-override",id,key,{});
}
uintptr_t prefill(unsigned char *win){
    const auto site=reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image;
    guardTitle(win);
    auto* pending=beforeAirRefresh(win);
    sampleEdit(win,"before-prefill");
    auto result=nativePrefill(win);
    afterAirRefresh(win,pending);
    followTitle(win,"same-prefill");
    if(win && win==designer.win && designer.title.card)
        finishRoleTitle(win,"role-prefill");
    else if(site==0x1820d4c)applyDraftName(win);
    sampleEdit(win,"after-prefill");
    return result;
}
bool installNames(){
    auto *fn=reinterpret_cast<void*>(image+0x1822a50);
    void *trampoline{};
    if(std::memcmp(fn,"\x48\x89\x5c\x24\x08\x57\x48\x83\xec\x40",10) ||
       std::memcmp(reinterpret_cast<void*>(image+0x237a4d0),"\x48\x89\x5c\x24\x08\x57\x48\x83\xec\x20",10) ||
       MH_CreateHook(fn,reinterpret_cast<void*>(&prefill),&trampoline)!=MH_OK)return false;
    nativePrefill=reinterpret_cast<Prefill>(trampoline);
    return MH_EnableHook(fn)==MH_OK;
}
