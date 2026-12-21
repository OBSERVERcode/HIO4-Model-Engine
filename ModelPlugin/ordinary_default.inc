// Reuse the engine model panel's separate default preview. An empty selection
// represents the check mark; the preview alone must never dirty a variant.
const Group* ordinaryGroup(unsigned char* panel){
    if(!crossCountry || !panel || !state.win ||
       panel!=static_cast<unsigned char*>(state.win)+0x5ad0 || !state.pack ||
       !profileRules().get(state.pack).model || !enabledPack())return nullptr;
    auto* variant=get<void*>(get<void*>(state.win,0x1e30),0xb48);
    if(!variant || state.variant!=variant || state.pendingToken!=get<uint64_t>(variant,8) ||
       !owned(variant) || state.pack!=lookup(equipmentId(variant)))return nullptr;
    return findGroup(state.pack->equipment);
}
void ordinaryDefault(unsigned char* panel){
    if(updating)return;
    auto* group=ordinaryGroup(panel);
    if(!group)return;
    const auto* first=defaultCard(group,get<Rows>(panel,0x58));
    if(!first || panelDefault(panel).view()==first->entity)return;
    Picking guard;
    if(syncDefault(panel,group,first))
        logEvent("ordinary-default-preview",group->id,first->entity,{});
}
bool ordinaryToggle(void* control,const GameText* input,uintptr_t site){
    if(!state.win || !input || updating || site==0x1fed828 ||
       control!=static_cast<unsigned char*>(state.win)+0x5ad8)return false;
    auto* panel=static_cast<unsigned char*>(control)-8;
    const auto rows=get<Rows>(panel,0x58);
    if(!defaultClick(site,input,rows))return false;
    auto* group=ordinaryGroup(panel);
    const auto* first=defaultCard(group,rows);
    if(!first || panelDefault(panel).view()!=first->entity)return false;
    const auto* next=toggle(input,selection(panel),rows);
    const bool checked=!next->length;
    Picking guard;
    pick(control,next);
    if(ordinaryGroup(panel)!=group ||
       !defaultMatches(*first,selection(panel),panelDefault(panel),checked))return true;
    logEvent(checked?"ordinary-default-on":"ordinary-default-off",group->id,first->entity,{});
    linkOrdinary(first->entity);
    return true;
}
