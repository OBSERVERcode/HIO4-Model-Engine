// Only a fresh default with a confirmed localized title can be followed.
// The snapshot belongs to this editor, never to a list row or a saved variant.
bool stillDefault(unsigned char* win){
    const auto& state=designer.same;
    if(!state.card || !state.text.box || !designer.blank || !crossCountry ||
       designer.mode==pickname::Mode::off || !liveDefault(win,state.group) ||
       findGroup(state.group->id)!=state.group ||
       get<unsigned char*>(win,0x10460)!=state.text.box)return false;
    auto* panel=win+0x12190;
    return !selection(panel).length && panelDefault(panel).view()==state.card->entity &&
           defaultCard(state.group,get<Rows>(panel,0x58))==state.card;
}
bool knownTitle(unsigned char* win){
    auto& state=designer.same;
    auto* box=get<unsigned char*>(win,0x10460);
    if(!box || box!=state.text.box)return false;
    auto native=state.native;
    return pickname::matches(editValue(box),state.text.last) || native.canChange(box,editValue(box));
}
void guardTitle(unsigned char* win){
    if(!win || win!=designer.win || updating || !designer.same.card)return;
    if(!knownTitle(win)){
        logEvent("same-stop-edit",designer.same.group->id,{},{});
        designer.same={};
    }
}
void followTitle(unsigned char* win,const char* stage){
    if(!win || win!=designer.win || updating || !designer.same.card)return;
    guardTitle(win);
    if(!stillDefault(win))return;
    auto& state=designer.same;
    auto* box=get<unsigned char*>(win,0x10460);
    if(pickname::matches(editValue(box),state.text.last))return;
    // Rewrite only the original native prefill. Never reselect a model or
    // restore its icon on this path: the player may have picked another icon.
    if(designer.mode==pickname::Mode::protect)track=state.native;
    Picking guard;
    const auto* card=state.card;
    const auto* group=state.group;
    logEvent(stage,group->id,card->entity,{});
    updatePickName(win,group,card->entity);
    if(win==designer.win && state.card==card && state.group==group &&
       (get<unsigned char*>(win,0x10460)!=box || !pickname::matches(editValue(box),state.text.last))){
        logEvent("same-stop-mismatch",group->id,card->entity,{});
        state={};
    }
}
