struct Picking {Picking(){updating=true;}~Picking(){updating=false;}};
bool liveDefault(unsigned char* win,const Group* g){
    return win && g && designer.win==win && designer.defaults==g && g->sov==soviet &&
           !updating && !designer.selecting && owned(win+0x5070) &&
           equipmentId(win+0x5070)==g->id && enabledPack();
}
void applyDefault(unsigned char* win,const Group* group,const Pair* card,
                  const GameText* input,bool checked,const char* stage){
    Picking guard;
    auto* panel=win+0x12190;
    pick(panel+8,input);
    // Only static keys survive a native redraw. No borrowed row is read again.
    if(designer.win!=win || designer.defaults!=group || equipmentId(win+0x5070)!=group->id)return;
    if(!defaultMatches(*card,selection(panel),panelDefault(panel),checked)){
        logEvent("checkbox-mismatch",group->id,selection(panel).view(),panelDefault(panel).view());
        return;
    }
    logEvent(stage,group->id,card->entity,card->texture);
    linkSpecial(win,card->entity);
    updatePickName(win,group,card->entity,card);
}
bool handleCheckbox(void* control,const GameText* input,uintptr_t site){
    auto* win=designer.win;
    const auto* g=designer.defaults;
    if(!win || control!=win+0x12198 || !input || site==0x1820cbb || updating || designer.selecting)return false;
    auto* panel=win+0x12190;
    auto rows=get<Rows>(panel,0x58);
    if(!defaultClick(site,input,rows) || !liveDefault(win,g))return false;
    const auto* first=defaultCard(g,rows);
    if(!first || panelDefault(panel).view()!=first->entity)return false;
    // The one-card native branch passes empty in both directions.
    const auto* next=toggle(input,selection(panel),rows);
    const bool check=!next->length;
    applyDefault(win,g,first,next,check,check?"checkbox-on":"checkbox-off");
    return true;
}
void commitDefault(unsigned char* win,const char* stage){
    if(!win || win!=designer.win)return;
    auto* g=designer.commit.take(designer.defaults,designer.role.model);
    if(!liveDefault(win,g))return;
    auto* panel=win+0x12190;
    const auto* first=defaultCard(g,get<Rows>(panel,0x58));
    if(!first || panelDefault(panel).view()!=first->entity)return;
    GameText empty{};
    applyDefault(win,g,first,&empty,true,stage);
}
#include "air_name.inc"
#include "same_role.inc"
using RefreshDesigner=uintptr_t(*)(unsigned char*);
RefreshDesigner originalRefresh{};
uintptr_t refreshDesigner(unsigned char* self){
    auto* previous=refreshing;
    refreshing=self-0x28;
    guardTitle(self-0x28);
    auto* pending=beforeAirRefresh(self-0x28);
    const auto result=originalRefresh(self);
    refreshing=previous;
    afterAirRefresh(self-0x28,pending);
    if(previous!=self-0x28)followTitle(self-0x28,"same-refresh");
    if(previous!=self-0x28)commitDefault(self-0x28,"role-default-end");
    return result;
}
#ifndef C2_REPLAY
bool installRefresh(){
    auto* fn=reinterpret_cast<void*>(image+0x1829ed0);
    void* old{};
    if(std::memcmp(fn,"\x40\x55\x53\x56\x57\x41\x54\x41\x55",9) ||
       MH_CreateHook(fn,reinterpret_cast<void*>(&refreshDesigner),&old)!=MH_OK)return false;
    originalRefresh=reinterpret_cast<RefreshDesigner>(old);
    return MH_EnableHook(fn)==MH_OK;
}

#endif
