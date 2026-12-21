// The game can populate the list before or after the initial native prefill.
// Only a fresh, owned draft can join these two events. Never cache a row pointer.
void initialName(unsigned char* win, bool prefill){
    auto& task=designer.initial;
    const auto* group=designer.defaults;
    if(!crossCountry || win!=designer.win || task.done || !designer.blank ||
       designer.mode==pickname::Mode::off || !liveDefault(win,group) ||
       findGroup(group->id)!=group)return;
    auto* box=get<unsigned char*>(win,0x10460);
    if(prefill){
        if(task.prefilled)return;
        task.prefilled=true;
        if(!box || !task.native.capture(box,editValue(box))){task.cancel();return;}
    }else task.bound=true;
    if(!task.bound || !task.prefilled)return;
    task.done=true;
    if(!box || !task.native.canChange(box,editValue(box)))return;
    auto* panel=win+0x12190;
    const auto* card=defaultCard(group,get<Rows>(panel,0x58));
    if(!card || panelDefault(panel).view()!=card->entity ||
       (selection(panel).length && selection(panel).view()!=card->entity))return;
    // Respects follow/off and protect via the same localized picker as a manual click.
    if(designer.mode==pickname::Mode::protect)track=task.native;
    if(selection(panel).length)return;
    const auto native=task.native;
    designer.same={};
    GameText empty{};
    applyDefault(win,group,card,&empty,true,"initial-default");
    if(!liveDefault(win,group) || !designer.blank || designer.same.text.box!=box ||
       get<unsigned char*>(win,0x10460)!=box || !defaultMatches(*card,selection(panel),panelDefault(panel),true))return;
    designer.same={group,card,native,designer.same.text,linked(group,card->entity)!=nullptr};
    logEvent("initial-default-verified",group->id,card->entity,{});
}
