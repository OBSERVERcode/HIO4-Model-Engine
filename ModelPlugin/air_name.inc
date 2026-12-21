// Shared across the existing refresh, prefill and redraw callbacks. Only
// restore a name owned by the active selection. Never repick a model or icon.
pickname::EditText editValue(const unsigned char*);
void refreshBox(unsigned char*);

bool selectedTitle(unsigned char* win,const AirName& task){
    if(!task.card || !task.group || !liveDefault(win,task.group) ||
       findGroup(task.group->id)!=task.group || designer.mode==pickname::Mode::off ||
       get<unsigned char*>(win,0x10460)!=task.text.box)return false;
    auto* panel=win+0x12190;
    const auto rows=get<Rows>(panel,0x58);
    if(!sane(rows) || rows.count<2)return false;
    const auto chosen=selection(panel).view();
    if(chosen.empty())
        return defaultCard(task.group,rows)==task.card && panelDefault(panel).view()==task.card->entity;
    if(chosen!=task.card->entity)return false;
    for(int i=1;i<rows.count;++i)
        if(rows.data[i].text.second.view()==chosen)return true;
    return false;
}
const Pair* beforeAirRefresh(unsigned char* win){
    auto& task=designer.air;
    if(!win || win!=designer.win || updating || !task.card)return nullptr;
    if(!selectedTitle(win,task))return nullptr;
    auto* box=get<unsigned char*>(win,0x10460);
    if(!box)return nullptr;
    auto previous=task.previous;
    auto native=designer.same.native;
    // A late refresh is valid for as long as our verified title is present.
    // Only accept the outgoing title briefly during a role transition.
    if(!pickname::matches(editValue(box),task.text.last) &&
       !(GetTickCount64()-task.started<=600 && previous.canChange(box,editValue(box))) &&
       !(designer.same.card==task.card && native.canChange(box,editValue(box)))){
        logEvent("component-preserve-edit",task.group->id,task.card->entity,{});
        task={};
        designer.same={};
        return nullptr;
    }
    return task.card;
}
void afterAirRefresh(unsigned char* win,const Pair* card){
    auto& task=designer.air;
    if(!card || win!=designer.win || updating || task.card!=card || !selectedTitle(win,task))return;
    auto* box=get<unsigned char*>(win,0x10460);
    if(!box)return;
    const auto value=editValue(box);
    if(pickname::matches(value,task.text.last)){
        if(!task.verified){
            task.verified=true;
            logEvent("component-verified",task.group->id,card->entity,{});
            if(!designer.blank){Picking guard;refreshBox(box);}
        }
        return;
    }
    // We observed the input immediately before the native callback. A
    // pre-existing player edit disarms in beforeAirRefresh instead.
    if(!pickname::sane(value))return;
    const auto saved=task;
    if(designer.mode==pickname::Mode::protect &&
       (!designer.blank || !track.capture(box,value)))return;
    Picking guard;
    updatePickName(win,saved.group,card->entity);
    if(win!=designer.win || task.card!=card || task.group!=saved.group)return;
    if(get<unsigned char*>(win,0x10460)!=box || !pickname::matches(editValue(box),saved.text.last)){
        task={};
        return;
    }
    task.verified=false;
    logEvent("component-name-restored",saved.group->id,card->entity,{});
}
