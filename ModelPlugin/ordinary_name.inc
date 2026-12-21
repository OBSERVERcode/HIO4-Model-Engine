// Called from the ordinary upgrade panel only. Never write directly to an equipment variant.
struct RoleName {string_view id,entity;};
constexpr RoleName roleNames[]={
#include "role_names.inc"
};
string_view ordinaryCard(const upgrade::Set &pack,string_view entity){
    for(const auto &card:pack.cards)if(entity==card.entity)return card.entity;
    if(entity.starts_with("H4M_H4U_"))
        for(const auto &role:roleNames)
            if(role.id==pack.equipment && role.entity==entity)return role.entity;
    return {};
}
struct OrdinaryNameSession {
    void *win{},*variant{};
    uint64_t token{};
    const upgrade::Set *pack{};
    pickname::Mode mode{pickname::Mode::off};
    bool blank{};
    pickname::Track tracked{};
    char lastKey[241]{};
    bool refreshing{},reported{};
    bool current()const{
        return win && variant && pack && win==state.win && variant==state.variant &&
               token==state.pendingToken && pack==state.pack;
    }
};
thread_local OrdinaryNameSession ordinaryName{};
unsigned char *ordinaryBox(void *window){
    auto *root=get<void*>(window,0x1e28);
    constexpr resetButton::TextView key{"variant_name",12};
    // The native open and save paths query an edit box. The icon lookup is a different method.
    auto find=method<void*(*)(void*,const resetButton::TextView*,bool)>(root,0x80);
    auto *box=find?static_cast<unsigned char*>(find(root,&key,true)):nullptr;
    if(box && !pickname::sane(editValue(box))){
        logLine("ordinary | variant_name edit layout rejected");
        return nullptr;
    }
    return box;
}
void clearOrdinaryName(void *window){
    if(ordinaryName.win==window)ordinaryName={};
}
void beginOrdinaryName(){
    auto &s=ordinaryName;
    if(s.current())return; // preserve the first input across redraws
    s={};
    if(!state.win || !state.variant || !state.pack || !rules.get(state.pack).model)return;
    const auto id=state.pack->equipment;
    const auto mode=pickMode(id);
    s={state.win,state.variant,state.pendingToken,state.pack,mode,blankBase(state.variant),{}};
    if(mode==pickname::Mode::off)return;
    auto *box=ordinaryBox(s.win);
    if(!box){nameResult("ordinary-no-control",id,"variant_name");return;}
    if(mode==pickname::Mode::protect && s.blank)s.tracked.capture(box,editValue(box));
    nameResult(s.blank?"ordinary-open":"ordinary-open-existing",id,"variant_name");
}
// Inspect the same text the native save code reads, without recording player input.
bool ordinaryMatches(void *window){
    auto &s=ordinaryName;
    if(!s.current() || !s.lastKey[0] || window!=s.win || !state.picked)return false;
    auto *box=ordinaryBox(window);
    return box && pickname::matches(editValue(box),s.tracked.last);
}
void auditOrdinaryName(void *window,const char *phase){
    auto &s=ordinaryName;
    if(!s.current() || !s.lastKey[0] || window!=s.win || !state.picked || s.refreshing)return;
    if(!std::strcmp(phase,"refresh")){
        if(s.reported)return;
        s.reported=true;
    }
    const bool match=ordinaryMatches(window);
    char line[560]{};
    auto id=s.pack->equipment;
    std::snprintf(line,sizeof line,"name-check | %s id=%.*s key=%s result=%s",phase,
                  int(id.size()),id.data(),s.lastKey,match?"match":"changed");
    logLine(line);
}
void changeOrdinaryName(string_view entity,bool reset){
    auto &s=ordinaryName;
    if(!s.current() || s.mode==pickname::Mode::off || !state.picked || state.resetRequested!=reset)return;
    if(s.refreshing)return;
    s.lastKey[0]=0;
    s.reported=false;
    const auto id=s.pack->equipment;
    auto *box=ordinaryBox(s.win);
    if(!box){nameResult("ordinary-no-control",id,"variant_name");return;}
    string_view code{};
    if(!reset){
        code=keyFor(ordinaryCard(*s.pack,entity));
        if(code.empty() || code.size()>225)return;
        if(s.mode==pickname::Mode::protect && (!s.blank || !s.tracked.canChange(box,editValue(box)))){
            nameResult(s.blank?"ordinary-preserve-edited":"ordinary-preserve-existing",id,code);
            return;
        }
    }
    char key[241]{};
    TextPair text{};
    struct Guard{TextPair *t;~Guard(){api.release(t);}} guard{&text};
    if(reset){
        if(id.empty() || id.size()>225)return;
        std::snprintf(key,sizeof key,"H4_DESIGN_%s_%.*s",crossCountry?country():(s.pack->sov?"SOV":"USA"),int(id.size()),id.data());
        api.translate(&text.first,key,nullptr,0);
    }else translatePick(code,key,text);
    const auto next=text.first.view();
    pickname::Expected expected{};
    if(!draftname::valid(next,key) || !expected.decode(next)){
        nameResult("ordinary-no-name",id,key);
        return;
    }
    const auto before=s;
    s.refreshing=true;
    if(!pickname::matches(editValue(box),expected))setOrdinaryText(box,text.first);
    s.refreshing=false;
    if(!before.current() || !s.current() || ordinaryBox(before.win)!=box ||
       !s.tracked.begin(box,editValue(box),next)){
        s.tracked.clear();
        nameResult("ordinary-readback-mismatch",id,key);
        return;
    }
    // The edit's backing string can already match while its rendered label is stale.
    // Always redraw, even if the same model was selected a second time.
    s.refreshing=true;
    const bool drawn=paintOrdinaryName(box);
    s.refreshing=false;
    if(!drawn || !before.current() || !s.current() || ordinaryBox(before.win)!=box ||
       !pickname::matches(editValue(box),expected)){
        s.tracked.clear();
        nameResult("ordinary-redraw-failed",id,key);
        return;
    }
    std::snprintf(s.lastKey,sizeof s.lastKey,"%s",key);
    nameResult(reset?"ordinary-reset":"ordinary-selected",id,key,next);
}

