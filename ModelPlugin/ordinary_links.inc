// Preview in the ordinary window, commit only during native Save.
namespace bridge {
using Save=void(*)(void*);
using ReadSprite=const Sprite*(*)(void*,bool);
using MakeModelChange=void*(*)(void*,void*,const GameText*);
Save nativeSave{};
ReadSprite readSprite{};
MakeModelChange makeChange{};
bool ordinaryReady=false;
#include "single_icon.inc"
struct SaveContext{
    void *win{},*variant{};
    const Card *card{};
    Sprite imageValue{};
    bool changedExisting{},creating{},attempted{},sole{};
    const char* path()const{return card?card->texture:"<production-default>";}
};
thread_local SaveContext *saving=nullptr;
// Use the original ordinary "archetype" image, not the specialist icon list.
// The temporary Sprite is borrowed only while the normal variant painter runs.
struct Paint { void *variant; const Sprite *sprite; };
thread_local Paint *painting=nullptr;
void prepareSprite(SaveContext &context,string_view id){
    auto &sprite=context.imageValue;
    auto prepare=[&](){
        GameText path{};
        api.make(&path,context.path(),std::strlen(context.path()));
        reinterpret_cast<Sprite*(*)(Sprite*,int,GameText*,bool)>(image+0x14412a0)(&sprite,spriteKind(context.card),&path,true);
        return sprite.valid && (sprite.kind==0 || sprite.texture) && match::samePath(sprite.text.view(),context.path());
    };
    if(context.card && !prepare()){
        logEvent("ordinary-texture-missing",id,{},context.path());
        auto *other=state.resetRequested?nullptr:ordinaryTarget(*state.pack,findGroup(id),{});
        context.card=other==context.card?nullptr:other;
        if(context.card){
            reinterpret_cast<void(*)(Sprite*)>(image+0x15b420)(&sprite);
            sprite=Sprite{};
            if(!prepare())context.card=nullptr;
        }
    }
}
void paintOrdinary(bool clicked){
    if(!ordinaryReady || painting || saving || !state.picked || !state.pack)return;
    void *active=get<void*>(state.win,0x1e30);
    auto *variant=get<void*>(active,0xb48);
    if(!variant || !state.matches(state.win,variant,get<uint64_t>(variant,8)) ||
       !owned(variant) || windowPack(equipmentId(variant))!=state.pack)return;
    const auto id=state.pack->equipment;
    auto *root=get<void*>(active,0xb40);
    auto *renderer=get<void*>(active,0xb30);
    struct Key {const char *name;size_t length;} key{"archetype",9};
    auto find=method<void*(*)(void*,const Key*,bool)>(root,0x88);
    auto *icon=find?find(root,&key,true):nullptr;
    if(!icon || !renderer){if(clicked)logEvent("ordinary-no-control",id,{},{});return;}
    SaveContext context{state.win,variant,state.pending};
    prepareSprite(context,id);
    const auto &source=sourceSprite(variant);
    const auto *sprite=previewOverride(source,context.card?&context.imageValue:nullptr);
    Paint borrow{variant,sprite};
    GameText suffix{};
    api.make(&suffix,"_medium",7);
    // A blank source gets exactly the same draw as on window open. On a
    // previously overridden variant suppress only its 2D layer for this draw.
    painting=&borrow;
    using DrawVariant=bool(*)(void*,void*,void*,const GameText*);
    const bool ok=reinterpret_cast<DrawVariant>(image+0xb9c0e0)(renderer,icon,variant,&suffix);
    painting=nullptr;
    if(clicked){
        const char *path=context.card?context.path():(sprite?"<clear-override>":"<native-production>");
        logEvent(ok?"ordinary-preview":"ordinary-preview-unavailable",id,{},path);
    }
    reinterpret_cast<void(*)(Sprite*)>(image+0x15b420)(&context.imageValue);
}
// A pure icon reset has no upgrade cost and the game cannot otherwise see
// the extra UI change. Leave the paid-upgrade branch entirely native.
using RefreshSave=void(*)(void*);
RefreshSave nativeRefreshSave{};
bool canReset(){return ordinaryReady && state.pack && profileRules().get(state.pack).model;}
void refreshSave(void *win){
    nativeRefreshSave(win);
    if(win && win==state.win && !saving && !painting && !updating)syncEntry(win,"refresh");
    if(!state.resetRequested || !state.picked || win!=state.win || !canReset() || saving)return;
    auto *active=get<void*>(win,0x1e30);
    auto *variant=get<void*>(active,0xb48);
    if(!variant || !state.matches(win,variant,get<uint64_t>(variant,8)) || !owned(variant) ||
       get<int64_t>(active,0xb58)!=0 || !enabledPack())return;
    if(state.pending){
        if(currentIcon(variant)==state.pending->texture)return;
    }else{
        if(usesProductionImage(sourceSprite(variant)))return;
    }
    auto *button=reinterpret_cast<void*(*)(void*)>(image+0xfb2610)(static_cast<unsigned char*>(win)+0x608);
    if(auto enable=method<void(*)(void*)>(button,0x298))enable(button);
}
// Same notifying edit setter as the ordinary panel's initial name assignment.
void setOrdinaryText(unsigned char *box,const GameText &text){
    reinterpret_cast<void(*)(void*,const GameText*)>(image+0x237a3e0)(box+0x80,&text);
}
// Vanilla completes both initial-name branches by rebuilding the visible edit-box label.
bool paintOrdinaryName(unsigned char *box){
    if(!box || !get<void*>(box,0x1b0))return false;
    reinterpret_cast<void(*)(void*)>(image+0x237cab0)(box);
    return true;
}
#include "ordinary_name.inc"
void resetResearchIcon(){
    if(!canReset() || saving || painting || updating || !state.win || resetButton::window!=state.win)return;
    auto *variant=get<void*>(get<void*>(state.win,0x1e30),0xb48);
    if(!variant || variant!=state.variant || state.pendingToken!=get<uint64_t>(variant,8) ||
       !owned(variant) || windowPack(equipmentId(variant))!=state.pack || !enabledPack())return;
    const auto id=state.pack->equipment;
    const auto name=reinterpret_cast<const GameText*>(static_cast<unsigned char*>(variant)+0x28)->view();
    const auto *preset=presetFor(id,name,savedEntity(variant),currentIcon(variant));
    auditOrdinaryName(state.win,"before-reset");
    state.resetIcon(preset);
    paintOrdinary(true);
    logEvent("ordinary-reset",id,{},preset?preset->texture:"<production-default>");
    changeOrdinaryName({},true);
    if(state.win){
        refreshSave(state.win);
        auditOrdinaryName(state.win,"post-reset");
    }
}
void linkOrdinary(string_view entity){
    if(!ordinaryReady || !state.win || !state.pack || state.pack->cards.empty())return;
    // The native selection string can be replaced during a redraw.
    const auto selected=ordinaryCard(*state.pack,entity);
    const bool wasReset=state.resetRequested;
    state.clear();
    if(wasReset)refreshSave(state.win);
    auto *variant=get<void*>(get<void*>(state.win,0x1e30),0xb48);
    if(!profileRules().get(state.pack).model || !enabledPack() || !variant ||
       !owned(variant) || windowPack(equipmentId(variant))!=state.pack)return;
    const auto *group=findGroup(state.pack->equipment);
    if(group && !group->autoLink)return;
    state.bind(state.win,variant,state.pack,get<uint64_t>(variant,8));
    state.select(ordinaryTarget(*state.pack,group,entity));
    paintOrdinary(true);
    logEvent("ordinary-pending",state.pack->equipment,selected,state.pending?state.pending->texture:"<production-default>");
    if(!selected.empty()){
        changeOrdinaryName(selected,false);
        if(ordinaryName.current() && ordinaryName.lastKey[0]){
            refreshSave(state.win);
            auditOrdinaryName(state.win,"post-pick");
        }
    }
}
const Sprite *forNewVariant(void *variant,bool automatic){
    const auto site=reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image;
    if(site==0xb9c15c && automatic && painting && painting->variant==variant && painting->sprite)return painting->sprite;
    if(site==0x1fecc26 && saving && automatic && saving->variant==variant){
        saving->creating=true;
        logEvent("ordinary-new",equipmentId(variant),{},saving->path());
        return saveImage(sourceSprite(variant),saving->card?&saving->imageValue:nullptr);
    }
    return readSprite(variant,automatic);
}
void *forExisting(void *storage,void *variant,const GameText *name){
    const auto site=reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image;
    if(saving && saving->variant==variant)saving->attempted=true;
    auto *cmd=makeChange(storage,variant,name);
    if(site==0x1fec914 && saving && saving->variant==variant && cmd &&
       reinterpret_cast<const unsigned char*>(name)==static_cast<unsigned char*>(saving->win)+0x6160){
        auto allowed=method<bool(*)(void*,int)>(cmd,0x48);
        saving->changedExisting=allowed && allowed(cmd,0);
    }
    return cmd;
}
// Save closes the editor before returning. Submit the paired icon while the
// native source and session are still bound. Never submit from Cancel.
Save nativeClose{};
void closeOrdinary(void *win){
    if(!saving)auditOrdinaryName(win,"before-close");
    clearOrdinaryName(win);
    const auto site=reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image;
    if(win && win==state.win){
        if(site==0x1fecf1f && saving && saving->win==win && !saving->creating && state.picked){
            auto *variant=get<void*>(get<void*>(win,0x1e30),0xb48);
            if(variant && variant==saving->variant && state.matches(win,variant,get<uint64_t>(variant,8))){
                const auto id=state.pack->equipment;
                const auto selected=reinterpret_cast<const GameText*>(static_cast<unsigned char*>(win)+0x6160)->view();
                // Re-selecting the current model generates no model-change command.
                if(saving->changedExisting || selected==savedEntity(variant)){
                    const bool ok=commitIcon(win,variant,saving->card);
                    logEvent(ok?"ordinary-existing":"ordinary-existing-declined",id,{},saving->path());
                }else if(saving->sole && !saving->attempted && !state.resetRequested &&
                         saving->card && saving->card==state.pending && selected==saving->card->entity &&
                         savedEntity(variant).empty() && get<int64_t>(get<void*>(win,0x1e30),0xb58)==0){
                    const bool ok=commitIcon(win,variant,saving->card);
                    logEvent(ok?"ordinary-single-icon":"ordinary-single-declined",id,selected,saving->path());
                }else logEvent(saving->attempted?"ordinary-model-declined":"ordinary-not-applied",id,selected,saving->path());
            }
        }
        state.clear();
    }
    nativeClose(win);
}
void saveOrdinary(void *win){
    if(!ordinaryReady || saving || !win || win!=state.win || !state.pack ||
       !profileRules().get(state.pack).model || !enabledPack()){nativeSave(win);return;}
    const auto id=state.pack->equipment;
    auto *variant=get<void*>(get<void*>(win,0x1e30),0xb48);
    if(!variant || !owned(variant) || !state.matches(win,variant,get<uint64_t>(variant,8)) ||
       windowPack(equipmentId(variant))!=state.pack){
        logEvent("ordinary-save-native",id,{},{});
        nativeSave(win);
        return;
    }
    const auto selected=reinterpret_cast<const GameText*>(static_cast<unsigned char*>(win)+0x6160)->view();
    auditOrdinaryName(win,"before-save");
    auto* group=findGroup(id);
    auto* mapped=ordinaryTarget(*state.pack,group,selected);
    if(crossCountry && selected.empty() && !state.resetRequested && state.pending){
        auto* panel=static_cast<unsigned char*>(win)+0x5ad0;
        auto* first=defaultCard(group,get<Rows>(panel,0x58));
        if(first && first->entity==panelDefault(panel).view() &&
           state.pending==ordinaryTarget(*state.pack,group,first->entity))mapped=state.pending;
    }
    SaveContext context{win,variant,state.saveTarget(mapped)};
    prepareSprite(context,id);
    if(crossCountry && state.picked && !state.resetRequested && context.card){
        auto *panel=static_cast<unsigned char*>(win)+0x5ad0;
        const auto rows=get<Rows>(panel,0x58);
        const auto freeChange=get<int64_t>(get<void*>(win,0x1e30),0xb58)==0;
        context.sole=singleIcon(state,findGroup(id),rows,selected,savedEntity(variant),context.card,freeChange);
        if(context.sole)logEvent("ordinary-single-ready",id,selected,context.path());
        else if(!freeChange)logEvent("ordinary-paid",id,selected,{});
        else if(!sane(rows))logEvent("ordinary-no-rows",id,selected,{});
    }
    logEvent("ordinary-save",id,selected,context.path());
    saving=&context;
    nativeSave(win);
    saving=nullptr;
    reinterpret_cast<void(*)(Sprite*)>(image+0x15b420)(&context.imageValue);
}
bool installOrdinary(){
    void *a{},*b{},*c{},*d{},*e{};
    auto *base=reinterpret_cast<unsigned char*>(image);
    if(MH_CreateHook(base+0x1feef30,reinterpret_cast<void*>(&refreshSave),&e)!=MH_OK ||
       MH_CreateHook(base+0x1fec370,reinterpret_cast<void*>(&closeOrdinary),&d)!=MH_OK ||
       MH_CreateHook(base+0x1fec630,reinterpret_cast<void*>(&saveOrdinary),&a)!=MH_OK ||
       MH_CreateHook(base+0xc35ba0,reinterpret_cast<void*>(&forNewVariant),&b)!=MH_OK ||
       MH_CreateHook(base+0x1a3ebd0,reinterpret_cast<void*>(&forExisting),&c)!=MH_OK)return false;
    nativeRefreshSave=reinterpret_cast<RefreshSave>(e);
    nativeClose=reinterpret_cast<Save>(d);
    nativeSave=reinterpret_cast<Save>(a);
    readSprite=reinterpret_cast<ReadSprite>(b);
    makeChange=reinterpret_cast<MakeModelChange>(c);
    for(auto offset:{0x1feef30,0x1fec370,0x1fec630,0xc35ba0,0x1a3ebd0})
        if(MH_QueueEnableHook(base+offset)!=MH_OK)return false;
    ordinaryReady=MH_ApplyQueued()==MH_OK;
    return ordinaryReady;
}
}
