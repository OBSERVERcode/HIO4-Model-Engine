// Called only on the ordinary upgrade window's UI thread.
using Click = void (*)(void*);
using UpdateRow = void (*)(void*,void*);
Click nativeClick=nullptr;
UpdateRow nativeRow=nullptr;
Rules rules{};
template<class T> T get(const void *p,size_t offset){
    T v{};
    if(p)std::memcpy(&v,static_cast<const unsigned char*>(p)+offset,sizeof v);
    return v;
}
template<class T> T method(void *object,size_t offset){
    return get<T>(get<void*>(object,0),offset);
}
std::string localized(const char *id){
    TextPair tmp{};
    api.translate(&tmp.first,id,nullptr,0);
    struct Guard {TextPair *t; ~Guard(){api.release(t);}} guard{&tmp};
    return std::string(tmp.first.view());
}
bool enabledPack(){
    static thread_local bool attempted=false;
    if(!attempted){
        attempted=true;
        try{
            cross::registry=workshop::discover(home,[](const std::string& msg){logLine(msg.c_str());},workshopRoot);
            if(cross::registry){
                crossCountry="*";
                ab::active=&cross::registry->inactive;
            }
        }catch(const std::exception& e){logLine(e.what());}
        catch(...){logLine("Workshop discovery failed");}
    }
    return bool(cross::registry);
}
const Rules &profileRules(){enabledPack();return ab::active?ab::active->buttons:rules;}

bool dualOwner(int owner){
    if(owner<=0 || !enabledPack())return false;
    if(cross::registry)return cross::registry->select(owner,tag);
    int id=0;tag(&id,"USA");
    if(id==owner){soviet=false;return true;}
    if(ab::active)return false;
    id=0;tag(&id,"SOV");
    if(id==owner){soviet=true;return true;}
    return false;
}
bool owned(void *variant){return variant && dualOwner(get<int>(variant,0x1c));}
void setLabel(void* control,string_view text){
    if(!control || text.empty())return;
    GameText tmp{};
    api.make(&tmp,text.data(),text.size());
    reinterpret_cast<void(*)(void*,GameText*)>(image+0x2351d90)(control,&tmp);
}
static string_view currentIcon(const void *variant);
void preview(void *icon,const Card &card);
    
bool hasStageTable(){return true;
}
bool blankBase(const void *variant){
    return variant && linking::blank(get<uint64_t>(variant,0x38),get<void*>(variant,0x400)!=nullptr,
                                    savedEntity(variant),currentIcon(variant));
}
void productionBase(void *row,void *variant,string_view id){
    if(!owned(variant))return;
    const auto *v=linking::viewFor(id);
    const auto *stage=ab::get(id);
    if(!v || (!v->title && v->prodIcon<0 && (!stage || stage->productionTexture.empty())) || !owned(variant) || !enabledPack())return;
    const bool base=blankBase(variant);
    static std::atomic<unsigned> events{};
    if(events++<120){
        char msg[256]{};
        std::snprintf(msg,sizeof msg,"stage | production id=%.*s mode=%s named=%d parent=%d model=%d icon=%d",
            int(id.size()),id.data(),base?"blank":"keep",int(get<uint64_t>(variant,0x38)!=0),
            int(get<void*>(variant,0x400)!=nullptr),int(!savedEntity(variant).empty()),int(!currentIcon(variant).empty()));
        logLine(msg);
    }
    if(!base)return;
    if(v->title){
        std::string key;
        if(stage){
            key=stage->productionTitle;
            if(key.empty() && stage->productionModel>=0 && stage->productionModel<int(stage->group.cards.size()))
                key=keyFor(stage->group.cards[stage->productionModel].entity);
        }
        if(!key.empty()){
            const auto value=localized(key.c_str());
            const bool ok=!value.empty() && value!=key && value.find('$')==value.npos;
            if(ok){
            if(auto *control=get<void*>(row,0x10e8)){
                trace::stage("production","title-write",id,{},{},key,value);
                setLabel(control,value);
            }
        }
            static std::atomic<unsigned> namesLogged{};
            if(namesLogged++<240)logLine(("name3 | blank "+std::string(id)+" key="+key+(ok?" resolved=":" unresolved=")+value).c_str());
        }
    }
    auto group=linking::findGroup(id);
    if(stage && !stage->productionTexture.empty()){
        preview(get<void*>(row,0x1108),Card{nullptr,0,stage->productionTexture.data()});
    }else if(group && v->prodIcon>=0 && v->prodIcon<int(group->cards.size())){
        const auto tex=group->cards[v->prodIcon].texture;
        
        if(auto *control=get<void*>(row,0x1108)){
            trace::stage("production","icon-preview",id,{},tex);
            preview(control,Card{nullptr,0,tex.data()});
        }
    }
}
void productionRow(void *row,void *variant){
    
    trace::Context area("production-query");
    nativeRow(row,variant);
    if(trace::active && row && variant){
        const auto code=equipmentId(variant);
        trace::stage("production","variant",code,savedEntity(variant),currentIcon(variant));
        if(!code.empty() && code.size()<241){
            try{
                const auto title=localized(std::string(code).c_str());
                trace::stage("production","lookup",code,{},{},code,title);
            }catch(...){}
        }
    }
    if(!owned(variant))return;
    // Stage labels only change UI controls. The original variant is left intact.
    constexpr string_view productionKeys[]={
#include "stage_keys.inc"
        ""};
    const auto id=equipmentId(variant);
    productionBase(row,variant,id);
    if(!id.empty() && std::find(std::begin(productionKeys),std::end(productionKeys),id)!=std::end(productionKeys)
        && owned(variant) && enabledPack()){
        const auto key=std::string("H4_PROD_")+country()+"_"+std::string(id);
        const auto value=localized(key.c_str());
        if(!value.empty() && value.find(key)==std::string::npos){
            
            if(auto *control=get<void*>(row,0x10f0)){
                trace::stage("production","subtitle-write",id,{},{},key,value);
                setLabel(control,value);
            }
            static std::atomic<unsigned> samples{};
            if(samples++<24)logLine(("production | "+key+" -> "+value).c_str());
        }
    }
    if(!profileRules().valid || id.empty() || profileRules().forId(id).variant)return;
    if(!owned(variant) || !enabledPack())return;
    void *control=get<void*>(row,0x10c0);
    void *manager=get<void*>(row,0x10b8);
    void *def=get<void*>(variant,0x3f8);
    if(!control||!manager||!def)return;
    auto designer=reinterpret_cast<bool(*)(void*,void*)>(image+0x1828ef0);
    if(designer(manager,def))return;
    if(auto hide=method<void(*)(void*)>(control,0x80)){
        hide(control);
        static_cast<unsigned char*>(control)[0x75]|=0x10;
    }
}

static const Sprite &sourceSprite(const void *variant){
    return *reinterpret_cast<const Sprite*>(static_cast<const unsigned char*>(variant)+0x458);
}
static string_view currentIcon(const void *variant){
    return variant?sourceSprite(variant).text.view():string_view{};
}
bool commitIcon(void *window,void *variant,const Card *card){
    if(!owned(variant))return false;
    const auto *pack=windowPack(equipmentId(variant));
    if(!pack || !profileRules().get(pack).model || !owned(variant) || !enabledPack())return false;
    if(get<void*>(get<void*>(window,0x1e30),0xb48)!=variant)return false;
    bool valid=!card || linking::isPreset(card,pack->equipment);
    for(const auto &candidate:pack->cards)if(card==&candidate)valid=true;
    if(!valid || !get<uint64_t>(variant,8))return false;
    auto *session=get<void*>(window,0x1e20);
    auto channel=method<void*(*)(void*)>(session,0x88);
    auto *bus=channel?channel(session):nullptr;
    if(!bus)return false;
    using Init=Sprite*(*)(Sprite*,int,GameText*,bool);
    using Create=void*(*)(void*,void*,Sprite*);
    using Allocate=void*(*)(size_t);
    using Submit=void(*)(void*,void*,int);
    auto init=reinterpret_cast<Init>(image+0x14412a0);
    auto create=reinterpret_cast<Create>(image+0x1a3ecc0);
    auto allocate=reinterpret_cast<Allocate>(image+0x25aa6fc);
    auto submit=reinterpret_cast<Submit>(image+0x22ce230);
    Sprite sprite{};
    if(card){
        if(match::samePath(currentIcon(variant),card->texture))return true;
        GameText text{};
        api.make(&text,card->texture,std::strlen(card->texture));
        init(&sprite,linking::spriteKind(card),&text,true);
        if(!sprite.valid || (sprite.kind==1 && !sprite.texture) || !match::samePath(sprite.text.view(),card->texture)){
            reinterpret_cast<void(*)(Sprite*)>(image+0x15b420)(&sprite);
            return false;
        }
    }else{
        if(linking::usesProductionImage(sourceSprite(variant)))return true;
        // Owned, empty game string. No command may move from a shared game Sprite.
        sprite=linking::productionDefault;
    }
    void *storage=allocate(0x60);
    if(!storage){
        reinterpret_cast<void(*)(Sprite*)>(image+0x15b420)(&sprite);
        return false;
    }
    auto *cmd=create(storage,variant,&sprite);
    if(!cmd)return false;
    auto allowed=method<bool(*)(void*,int)>(cmd,0x48);
    if(!allowed || !allowed(cmd,0)){
        if(auto release=method<void(*)(void*,int)>(cmd,0))release(cmd,1);
        return false;
    }
    submit(bus,cmd,0);
    return true;
}
using Open=void(*)(void*);
using Cleanup=void(*)(void*);
Open nativeOpen{};
Cleanup nativeCleanup{};
static linking::OrdinaryWindow state;
namespace bridge {void paintOrdinary(bool clicked);}
// Bind one ordinary-window button. Never keep a live binding past window cleanup.
namespace resetButton {
struct TextView{const char *name;size_t length;};
struct alignas(16) Function {
    void *vt{},*capture{};
    unsigned char reserved[40]{};
    void *self{};
};
static_assert(offsetof(Function,self)==0x38 && sizeof(Function)==64);
struct alignas(16) Slot {unsigned char data[0x5e0]{};};
static Slot slot{};
static void *window{},*root{};
static bool bound{};
void release(){
    if(bound)reinterpret_cast<void(*)(void*)>(image+0x2364660)(&slot);
    bound=false;window=root=nullptr;slot={};
}
void sync(void *win,bool show){
    auto *parent=get<void*>(win,0x1e28);
    if(!parent)return;
    if(bound && (window!=win || root!=parent))release();
    if(!bound){
        constexpr TextView key{"h4Default",9};
        using Find=void*(*)(void*,const TextView*,bool,bool);
        if(!reinterpret_cast<Find>(image+0x233c3e0)(parent,&key,true,true))return;
        GameText name{};
        name.length=key.length;
        std::memcpy(name.small,key.name,key.length);
        Function click{},empty{};
        click.vt=reinterpret_cast<void*>(image+0x2b23288);
        click.capture=&slot;
        click.self=&click;
        using Construct=void*(*)(void*,void*,const GameText*,Function*,Function*);
        reinterpret_cast<Construct>(image+0x2363a80)(&slot,parent,&name,&click,&empty);
        bound=true;
        if(!get<void*>(&slot,8)){release();return;}
        window=win;root=parent;
        logLine("ordinary | research icon button bound");
    }
    auto *control=get<void*>(&slot,8);
    if(auto toggle=method<void(*)(void*)>(control,show?0x78:0x80)){
        auto &flags=static_cast<unsigned char*>(control)[0x75];
        if(show)flags&=0xef;
        toggle(control);
        if(!show)flags|=0x10;
    }
}
}
namespace bridge {void resetResearchIcon();bool canReset();void beginOrdinaryName();void clearOrdinaryName(void*);
void auditOrdinaryName(void*,const char*);}
void cleanup(void *win){
    bridge::clearOrdinaryName(win);
    if(resetButton::window==win)resetButton::release();
    if(win==state.win)state={};
    nativeCleanup(win);
}
void syncEntry(void *win,const char *phase,void *expected=nullptr){
    static thread_local bool syncing=false;
    if(!win || syncing || !enabledPack())return;
    auto *active=get<void*>(win,0x1e30);
    auto *variant=get<void*>(active,0xb48);
    if(expected && expected!=variant)return;
    if(!variant || !owned(variant)){
        if(!expected){state={};resetButton::sync(win,false);}
        return;
    }
    const auto id=equipmentId(variant);
    if(!profileRules().valid || id.empty())return;
    
    struct Guard{bool &flag;~Guard(){flag=false;}} guard{syncing};
    syncing=true;
    const auto *context=windowPack(id);
    if(!context)return;
    state.bind(win,variant,context,get<uint64_t>(variant,8));
    const auto show=profileRules().get(context).model;
    auto *control=get<void*>(win,0x1838);
    if(auto toggle=method<void(*)(void*)>(control,show?0x78:0x80)){
        auto &flags=static_cast<unsigned char*>(control)[0x75];
        if(show)flags&=0xef;
        toggle(control);
        if(!show)flags|=0x10;
    }
    resetButton::sync(win,bridge::canReset());
    static std::atomic<unsigned> samples{};
    if(samples++<600){
        char msg[344]{};
        std::snprintf(msg,sizeof msg,"buttons | %s %s id=%.*s setup=%s model=%d default=%d",
            phase,country(),int(id.size()),id.data(),context->cards.empty()?"native":"registered",
            int(show && control),int(resetButton::bound && resetButton::window==win && bridge::canReset()));
        logLine(msg);
    }
}
void openWindow(void *win){
    nativeOpen(win);
    if(!win || !enabledPack()){state={};return;}
    syncEntry(win,"open");
    if(win!=state.win || !state.pack)return;
    bridge::beginOrdinaryName();
    if(state.picked)bridge::paintOrdinary(false);
    bridge::auditOrdinaryName(win,"refresh");
}
void preview(void *icon,const Card &card){
    if(!icon)return;
    Sprite s{};
    GameText path{},fallback{};
    api.make(&path,card.texture,std::strlen(card.texture));
    reinterpret_cast<Sprite*(*)(Sprite*,int,GameText*,bool)>(image+0x14412a0)(&s,1,&path,true);
    api.make(&fallback,"GFX_default",11);
    reinterpret_cast<bool(*)(void*,Sprite*,GameText*,int)>(image+0xb9c320)(icon,&s,&fallback,0);
    reinterpret_cast<void(*)(Sprite*)>(image+0x15b420)(&s);
}
void onClick(void *closure){
    if(resetButton::bound && get<void*>(closure,8)==&resetButton::slot){
        bridge::resetResearchIcon();
        return;
    }
    if(get<void*>(closure,8)==state.win && state.pack && !profileRules().get(state.pack).model)return;
    nativeClick(closure);
}
#include "auto_filter.inc"
#include "icon_filter.inc"
using Collect=void*(*)(void*,void*,const int*,void*);
Collect nativeCollect{};
void *collect(void *db,void *equipment,const int *owner,void *context){
    const auto site=reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image;
    auto *result=nativeCollect(db,equipment,owner,context);
    // Only the two interactive pool queries within a USA or SOV designer redraw.
    if(drawing.win && context && owner && (site==0xa4da7a || site==0xa4dada)){
        auto *variant=drawing.win+0x5070;
        if(!owned(variant) || get<int>(variant,0x1c)!=*owner)return result;
        const auto id=equipmentId(variant);
        const auto &policy=ab::active && ab::active->policies.contains(id)?
            ab::active->policies.at(id):modelMask::policy();
        const auto inherited=crossCountry && cross::registry && !drawing.group ?
            cross::registry->inheritedTexture(id,get<Rows>(drawing.win+0x12190,0x58)):string_view{};
        if(id.empty() || (!drawing.group && inherited.empty() && policy.source!=stock::patchOrStock) ||
           linking::findGroup(id)!=drawing.group)return result;
        auto *scratch=get<PoolList*>(context,0x10);
        const auto report=iconMask::filter(scratch,id,policy,inherited.empty()?drawing.models:1,inherited);
        static std::atomic<unsigned> events{};
        if(events++<800){
            char msg[512]{};
            std::snprintf(msg,sizeof msg,"filter-icons | %s %s %s id=%.*s models=%d apply=%d before=%d imported=%d other=%d removed=%d after=%d",
                country(),site==0xa4dada?"family":"equipment",policy.label(),int(id.size()),id.data(),drawing.models,
                int(report.applied),report.before,report.imported,report.unknown,report.removed,report.before-report.removed);
            logLine(msg);
        }
        return result;
    }
    if((site!=0xa51ce4 && site!=0xa51d4e) || !owner || *owner<=0 || !context)return result;
    auto *scratch=get<PoolList*>(context,0x10);
    if(!scratch || scratch->count<=0)return result;
    if(!dualOwner(*owner) || !enabledPack())return result;
    const int removed=filterPools(scratch);
    static std::atomic<unsigned> samples{},hits{};
    if((removed && hits++<12) || (!removed && samples++<4)){
        char msg[170]{};
        std::snprintf(msg,sizeof msg,"auto | %s removed=%d remaining=%d",country(),removed,scratch->count);
        logLine(msg);
    }
    return result;
}
