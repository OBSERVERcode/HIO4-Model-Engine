// Invoke the extra rule only at the ordinary upgrade window's open,
// refresh and visibility checks. No change to equipment classifications.
namespace button {
using namespace upgrade;
using Category = bool (*)(const void*);
using List = void (*)(void*,void*,void*,void*,void*,void*);
using Query = void* (*)(void*,void*,const unsigned char*,void*,void*,const int*,Rows*);
using Tag = int* (*)(int*,const char*);
Category category;
List list;
Query query;
Tag tag;
Api api{};
uintptr_t image;
thread_local bool ordinary=false;
thread_local bool specialistList=false;
namespace modelMask { const stock::Policy &policy(); }
struct IconSession{
    unsigned char *win{};
    const linking::Group *group{};
    int models{-1};
};
thread_local IconSession observed{},drawing{};
#include "icon_menu.inc"
#include "link_runtime.inc"
#include "ordinary_links.inc"
#include "match_runtime.inc"
#include "selection.inc"
#include "model_filter.inc"
    #include "division.inc"
#include "division_runtime.inc"
bool check(const void *equipment){
    auto site=reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image;
    if(equipment && upgradeCheck(site)){
        auto id=definitionId(equipment);
        if(profileRules().valid && pickerEntry(site,id,enabledPack())){
    
            auto show=profileRules().forId(id).model;
            static std::atomic<unsigned> samples{};
            if(samples++<600){
                char msg[256]{};
                std::snprintf(msg,sizeof msg,"picker | model=%d pass=%s id=%.*s",int(show),
                    site==openSite?"open":site==showSite?"show":"refresh",
                    int(std::min<size_t>(id.size(),160)),id.data());
                logLine(msg);
            }
            return show;
        }
    }
    return category(equipment);
}
void refresh(void *window,void *variant,void *subunit,void *unit,void *name,void *control){
    const bool saved=ordinary,previousSpecial=specialistList;
    const auto caller=reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image;
    ordinary=upgradeList(caller);
    specialistList=caller==0x182beab;
    
    {
        const char *kind=ordinary?"ordinary-models":specialistList?"models":nullptr;
        trace::Batch batch(kind,kind && trace::active?equipmentId(variant):string_view{});
        list(window,variant,subunit,unit,name,control);
        if(kind && trace::active && window && variant){
            auto live=get<Rows>(window,0x58);
            trace::modelList(batch,live);
        }
    }
    ordinary=saved;
    specialistList=previousSpecial;
    
    if(caller==0x182beab && window){
        auto *win=static_cast<unsigned char*>(window)-0x12190;
        bridge::sampleEdit(win,"before-model-sync");
        bridge::onList(window,variant);
        bridge::sampleEdit(win,"after-model-sync");
    }
    // The same panel is reused between types. A native show callback may be
    // skipped for UTT definitions. Rebind only to the exact active variant.
    if(upgradeList(caller) && window && variant && enabledPack()){
        auto *win=static_cast<unsigned char*>(window)-0x5ad0;
        syncEntry(win,"list",variant);
    bridge::ordinaryDefault(static_cast<unsigned char*>(window));
    }
}
void *candidates(void *result,void *variant,const unsigned char *subunit,void *unit,
                 void *name,const int *owner,Rows *rows){
    const bool here=(ordinary || specialistList) && reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image==0x1e5f5df;
    auto answer=query(result,variant,subunit,unit,name,owner,rows);
    if(division::active && reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image==division::querySite)
        division::record(variant,subunit,owner,rows);
    
    if(trace::active && !here && !ordinary && !specialistList && (trace::scope || subunit)){
        trace::candidates(rows,variant?equipmentId(variant):string_view{},subunit!=nullptr);
    }
    if(!here || !variant || !rows) return answer;
    const auto id=equipmentId(variant);
    if(id.empty() || !owner || !owned(variant) || !enabledPack())return answer;
    if(ordinary && crossCountry && *owner==get<int>(variant,0x1c) &&
       id.find("mechanized_equipment_")!=string_view::npos && sane(*rows)){
        bridge::logEvent("ordinary-native-first",id,rows->count>1?rows->data[1].text.second.view():string_view{},
                         ab::get(id)?"registered":"native");
    }
    if(crossCountry){
        if(*owner!=get<int>(variant,0x1c))return answer;
        if(stock::isolate(id,*rows,api.release))
            bridge::logEvent("pool-isolated",id,{},{});
        if(!selection::enabled() && !ab::get(id) && !stock::hasInherited(id,*rows))return answer;
    }
    if(specialistList){
        if(sane(*rows)){
            if(ab::active && owner && get<int>(variant,0x1c)==*owner){
                if(auto *s=lookup(id))supplement(api,*rows,*s);
            }
            modelMask::run(id,*rows,false,savedEntity(variant));
        }
        else logLine("filter | designer unexpected list, native retained");
        return answer;
    }
    const auto saved=savedEntity(variant);
    const Set *pack=profileRules().valid?lookup(id):nullptr;
    int added=0;
    const char* status="native";
    if(!sane(*rows)) status="unexpected-list";
    else if(pack){
        if(owner && dualOwner(*owner) && pack->sov==soviet && enabledPack()){
            auto flags=profileRules().get(pack);
            if(!flags.model){
                // Only clear the scratch list. Keep the engine's first, default row.
                while(rows->count>1)api.release(&rows->data[--rows->count].text);
                logLine("upgrade | model disabled");
                return answer;
            }
            added=supplement(api,*rows,*pack);
            status=added?"supplemented":"existing-or-missing-keys";
        } else status="other-owner";
    }
    const int nativeCount=rows->count-1-added;
    if(sane(*rows))modelMask::run(id,*rows,true,saved);
    static std::atomic<unsigned> events{};
    if(events.fetch_add(1)<300){
        char msg[940]{};
        auto icon=currentIcon(variant);
        std::snprintf(msg,sizeof msg,"upgrade | country=%s equipment=%.*s native=%d added=%d choices=%d state=%s current=%.*s icon=%.*s",
            country(),int(std::min<size_t>(id.size(),160)),id.empty()?"":id.data(),
            nativeCount,added,rows->count-1,status,
            saved.empty()?7:int(std::min<size_t>(saved.size(),240)),saved.empty()?"default":saved.data(),icon.empty()?7:int(std::min<size_t>(icon.size(),240)),icon.empty()?"default":icon.data());
        logLine(msg);
    }
    return answer;
}
bool attach(unsigned char *base){
    if(std::memcmp(base+0xcf8c40,"\x40\x53\x48\x83\xec\x20\x48\x8b",8) ||
       std::memcmp(base+0x1e5f4f0,"\x48\x8b\xc4\x48\x89\x58\x08\x48",8) ||
       std::memcmp(base+0x19be890,"\x48\x89\x5c\x24\x08\x48\x89\x74",8) ||
       std::memcmp(base+0x19ba7d0,"\x48\x89\x6c\x24\x18\x48\x89\x74",8) ||
       std::memcmp(base+0x11f280,"\x48\x89\x5c\x24\x10\x48\x89\x6c",8) ||
       std::memcmp(base+0xc0af90,"\x48\x89\x5c\x24\x10\x48\x89\x74",8)) return false;
    if(std::memcmp(base+0x1feff50,"\x48\x83\xec\x28\x48\x8b\x41\x08",8) ||
       std::memcmp(base+0x1df37b0,"\x48\x89\x5c\x24\x10\x48\x89\x74",8) ||
       std::memcmp(base+0x1a3ecc0,"\x4c\x89\x44\x24\x18\x48\x89\x4c",8) ||
       std::memcmp(base+0x14412a0,"\x48\x89\x5c\x24\x10\x48\x89\x6c",8)) return false;
    if(std::memcmp(base+0x1feebc0,"\x40\x57\x48\x83\xec\x20\x48\x8b",8) ||
       std::memcmp(base+0x1feb870,"\x48\x89\x5c\x24\x08\x48\x89\x74",8) ||
       std::memcmp(base+0xa4ba50,"\x48\x89\x5c\x24\x20\x48\x89\x54",8) ||
       get<void*>(base,0x2b23288+0x10)!=base+0x1feff50) return false;
    image=reinterpret_cast<uintptr_t>(base);
    tag=reinterpret_cast<Tag>(base+0xc0af90);
    api={reinterpret_cast<MakeText>(base+0x11f280),reinterpret_cast<Append>(base+0x19ba7d0),
         ui.translate,ui.release};
    void *a=nullptr,*b=nullptr,*c=nullptr,*d=nullptr,*e=nullptr,*f=nullptr,*g=nullptr,*h=nullptr;
    auto state=MH_CreateHook(base+0xcf8c40,reinterpret_cast<void*>(&check),&a);
    if(state==MH_OK) state=MH_CreateHook(base+0x1e5f4f0,reinterpret_cast<void*>(&refresh),&b);
    if(state==MH_OK) state=MH_CreateHook(base+0x19be890,reinterpret_cast<void*>(&candidates),&c);
    if(state==MH_OK) state=MH_CreateHook(base+0x1feff50,reinterpret_cast<void*>(&onClick),&d);
    if(state==MH_OK) state=MH_CreateHook(base+0x1df37b0,reinterpret_cast<void*>(&productionRow),&e);
    if(state==MH_OK) state=MH_CreateHook(base+0x1feebc0,reinterpret_cast<void*>(&openWindow),&f);
    if(state==MH_OK) state=MH_CreateHook(base+0x1feb870,reinterpret_cast<void*>(&cleanup),&g);
    if(state==MH_OK) state=MH_CreateHook(base+0xa4ba50,reinterpret_cast<void*>(&collect),&h);
    if(state!=MH_OK){logLine(MH_StatusToString(state));return false;}
    category=reinterpret_cast<Category>(a);
    list=reinterpret_cast<List>(b);
    query=reinterpret_cast<Query>(c);
    nativeClick=reinterpret_cast<Click>(d);
    nativeRow=reinterpret_cast<UpdateRow>(e);
    nativeOpen=reinterpret_cast<Open>(f);
    nativeCleanup=reinterpret_cast<Cleanup>(g);
    nativeCollect=reinterpret_cast<Collect>(h);
    for(auto offset:{0x1feb870,0x1feebc0,0xa4ba50,0x1df37b0,0x1feff50,0x19be890,0x1e5f4f0,0xcf8c40}){
        state=MH_QueueEnableHook(base+offset);
        if(state!=MH_OK) break;
    }
    if(state==MH_OK) state=MH_ApplyQueued();
    if(state==MH_OK) return true;
    logLine(MH_StatusToString(state));
    for(auto offset:{0xcf8c40,0x1e5f4f0,0x19be890,0x1feff50,0x1df37b0,0x1feb870,0x1feebc0,0xa4ba50}) MH_DisableHook(base+offset);
    return false;
}
}

