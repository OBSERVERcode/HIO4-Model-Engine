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
    struct AfterRole {
    SettleQueue queue{};
    RoleBinding binding{};
    Labels labels{};
    unsigned char *win{},*box{};
    const void *def{},*winType{},*boxType{};
    int owner{};
    void trace(const char *event)const{
        if(!binding.group)return;
        char line[320]{};
        const auto id=binding.group->id;
        std::snprintf(line,sizeof line,"role-settle | %s %s id=%.*s step=%u age=%llu",
          event,binding.group->sov?"SOV":"USA",int(id.size()),id.data(),queue.step,
          static_cast<unsigned long long>(GetTickCount64()-queue.start));
        logLine(line);
    }
    void clear(){
        queue.stop();
        *this={};
    }
    bool live()const{
        if(!binding.group || !binding.card || !win || !box || win!=designer.win ||
           designer.defaults!=binding.group || designer.mode==pickname::Mode::off ||
           designer.title.group!=binding.group || designer.title.card!=binding.card ||
           designer.title.started!=binding.stamp || designer.binding.input!=binding.input ||
           !accessible(win,0x12840) || get<const void*>(win,0)!=winType ||
           get<unsigned char*>(win,0x10460)!=box || !accessible(box,0xd0) ||
           get<const void*>(box,0)!=boxType)return false;
        auto *variant=win+0x5070;
        if(!def || get<const void*>(variant,0x3f8)!=def ||
           get<int>(variant,0x1c)!=owner || !accessible(def,0x38) ||
           !textAvailable(get<GameText>(def,0x18)) || upgrade::equipmentId(variant)!=binding.group->id)return false;
        const auto selection=get<GameText>(win,0x12820);
        if(!textAvailable(selection))return false;
        // A checked "default model" can clear the explicit entity in the draft.
        return selection.length ? selection.view()==binding.card->entity :
               !binding.group->cards.empty() && binding.card==&binding.group->cards.front();
    }
};
thread_local AfterRole after{};
void clearSettled(){
    if(after.queue.timer)after.trace(GetTickCount64()-after.queue.start>800?"not-dispatched":"cancelled");
    after.clear();
}
void CALLBACK settleTick(HWND,UINT,UINT_PTR event,DWORD){
    if(!after.queue.take(event))return;
    if(GetTickCount64()-after.queue.start>800){after.trace("expired");after.clear();return;}
    if(updating || designer.selecting || designer.title.writing || !after.live()){
        after.trace("context-changed");after.clear();return;
    }
    auto *box=after.box;
    const auto value=editValue(box);
    if(!readableEdit(value)){after.trace("edit-unavailable");after.clear();return;}
    trace::edit("settle-before",after.binding.group->id,value);
    const auto type=after.labels.classify(value);
    if(type==Generated::unknown){
        after.trace("other-text-preserved");
        designer.title.cancel();
        after.clear();return;
    }
    const auto *group=after.binding.group;
    const auto *card=after.binding.card;
    const auto stamp=after.binding.stamp;
    auto sameTask=[&]{return after.binding.stamp==stamp && after.binding.group==group &&
                              after.binding.card==card && after.box==box;};
    if(type!=Generated::same || after.queue.step==1){
        const auto code=keyFor(card->entity);
        if(code.empty() || code.size()>225){after.clear();return;}
        char key[241]{};
        TextPair title{};
        translatePick(code,key,title);
        struct Release{TextPair *t;~Release(){api.release(t);}} release{&title};
        if(!sameTask())return;
        if(!draftname::valid(title.first.view(),key) || !after.live()){
            after.trace("invalid-target");after.clear();return;
        }
        after.trace(type==Generated::raw?"repair-key":type==Generated::localized?"repair-localized":"refresh");
        designer.title.writing=true;
        setDraftText(box,title.first);
        if(!sameTask())return;
        designer.title.writing=false;
        if(!after.live()){after.trace("context-changed");after.clear();return;}
    }
    const auto now=editValue(box);
    const bool match=readableEdit(now) && pickname::matches(now,after.labels.expected);
    if(match && designer.mode==pickname::Mode::protect)track.capture(box,now);
    if(readableEdit(now))trace::edit("settle-after",group->id,now);
    after.trace(match?"verified":"mismatch");
    if(after.queue.step>=std::size(SettleQueue::delays)){
        designer.title.cancel();after.clear();
    }else if(!after.queue.schedule(&settleTick)){after.trace("schedule-failed");after.clear();}
}
void queueSettled(unsigned char *win){
    const auto &b=designer.binding;
    if(!win || !b.input || !b.card || b.group!=designer.defaults || !b.accepts(designer.title,b.input,GetTickCount64()))return;
    if(after.binding.group==b.group && after.binding.card==b.card && after.binding.stamp==b.stamp &&
       after.binding.input==b.input)return;
    clearSettled();
    auto *box=get<unsigned char*>(win,0x10460);
    if(!box || b.input!=box+0x80)return;
    const auto code=keyFor(b.card->entity);
    if(code.empty() || code.size()>225)return;
    char key[241]{};
    TextPair text{};
    translatePick(code,key,text);
    struct Guard{TextPair *t;~Guard(){api.release(t);}} guard{&text};
    if(!draftname::valid(text.first.view(),key) ||
       !after.labels.init(text.first.view(),b.group->id,[](string_view id){return localized(std::string(id).c_str());}))return;
    after.binding=b;
    after.win=win;after.box=box;
    after.winType=get<const void*>(win,0);after.boxType=get<const void*>(box,0);
    after.def=get<const void*>(win+0x5070,0x3f8);
    after.owner=get<int>(win+0x5070,0x1c);
    after.queue.start=GetTickCount64();
    if(after.queue.schedule(&settleTick))after.trace("queued");
    else{after.trace("schedule-failed");after.clear();}
}

