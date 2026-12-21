void nameResult(const char *state,string_view id,string_view key,string_view verified={}){
    static std::atomic<unsigned> samples{};
    trace::verified(state,id,key,verified);
    if(samples++>=nameSampleLimit)return;
    char line[850]{};
    std::snprintf(line,sizeof line,"test5 | %s id=%.*s key=%.*s verified=%.*s",state,
        int(std::min<size_t>(id.size(),110)),id.empty()?"":id.data(),
        int(std::min<size_t>(key.size(),245)),key.empty()?"":key.data(),
        int(std::min<size_t>(verified.size(),384)),verified.empty()?"":verified.data());
    logLine(line);
}
pickname::EditText editValue(const unsigned char *box){
    return get<pickname::EditText>(box,0x80+0x30);
}
// Prefer explicit bilingual names. The remaining cards use their own localized display text.
void translatePick(string_view code,char (&key)[241],TextPair &out){
    constexpr string_view overrides[]={
#include "pick_keys.inc"
        ""};
    std::snprintf(key,sizeof key,"H4_PICK_%.*s",int(code.size()),code.data());
    if(ab::active || std::find(std::begin(overrides),std::end(overrides),key)!=std::end(overrides)){
        api.translate(&out.first,key,nullptr,0);
        return;
    }
    std::snprintf(key,sizeof key,"%.*s",int(code.size()),code.data());
    TextPair label{};
    api.translate(&label.first,key,nullptr,0);
    struct Guard{TextPair *t;~Guard(){api.release(t);}} guard{&label};
    const auto cleaned=pickname::withoutTag(label.first.view());
    if(draftname::valid(cleaned,key))api.make(&out.first,cleaned.data(),cleaned.size());
}
void updatePickName(unsigned char *win,const linking::Group *group,string_view entity,const Pair* automatic){
    const auto mode=designer.mode;
    const bool blank=designer.blank;
    if(!group || designer.win!=win || !win || mode==pickname::Mode::off || designer.defaults!=group ||
       !owned(win+0x5070) || equipmentId(win+0x5070)!=group->id || !enabledPack())return;
    const auto id=group->id;
    if(!automatic && crossCountry && !designer.air.card && !designer.same.card){
        for(const auto& candidate:group->cards)
            if(candidate.entity==entity){automatic=&candidate;break;}
    }
    const auto cardKey=keyFor(entity);
    if(cardKey.empty() || cardKey.size()>225)return;
    auto *box=get<unsigned char*>(win,0x10460);
    if(mode==pickname::Mode::protect && !blank){
        nameResult("preserve-existing",id,cardKey);
        return;
    }
    if(!box){nameResult("no-control",id,cardKey);return;}
    if(mode==pickname::Mode::protect && (!track.box || !track.canChange(box,editValue(box)))){
        track.clear();
        nameResult("preserve-edited",id,cardKey);
        return;
    }
    char key[241]{};
    TextPair text{};
    translatePick(cardKey,key,text);
    struct Guard{TextPair *t;~Guard(){api.release(t);}} guard{&text};
    const auto next=text.first.view();
    pickname::Expected expected{};
    if(!draftname::valid(next,key) || !expected.decode(next)){
        nameResult("no-name",id,key);
        return;
    }
    pickname::Track previous{};
    const bool air=automatic && crossCountry && automatic->entity==entity;
    if(air)previous.capture(box,editValue(box));
    if(!pickname::matches(editValue(box),expected))setDraftText(box,text.first);
    if(designer.win!=win || designer.defaults!=group || designer.blank!=blank || designer.mode!=mode ||
       get<unsigned char*>(win,0x10460)!=box ||
       !(mode==pickname::Mode::replace ? pickname::matches(editValue(box),expected)
                                      : track.confirm(editValue(box),expected))){
        track.clear();
        nameResult("readback-mismatch",id,key);
        return;
    }
    // Redraw the visible text from the verified edit buffer using the game's
    // own designer refresh step. Do not log user-supplied text.
    if(air)
        designer.air={group,automatic,GetTickCount64(),{box,expected},previous};
    refreshBox(box);
    
    if(automatic && designer.blank && win==designer.win && designer.defaults==group &&
       get<unsigned char*>(win,0x10460)==box && pickname::matches(editValue(box),expected))
        designer.same.text={box,expected};
    nameResult(blank?"selected":"selected-existing",id,key,next);
    logEvent("title-display-refresh",id,entity,{});
}
