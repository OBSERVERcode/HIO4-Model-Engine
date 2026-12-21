// HOI4 1.20.2.1 division template model UI. The other caller of this
// wrapper checks a saved selection and must see all native candidates.
namespace division {
using Fill=void(*)(void*,Rows*,unsigned char,const void*);
Fill original=nullptr;
thread_local Batch *active=nullptr;
struct Scope {
    Batch *previous=active;
    explicit Scope(Batch *b){active=b;}
    ~Scope(){active=previous;}
};
struct ProfileGuard {
    const ab::Profile *profile=ab::active;
    const char *recipient=crossCountry;
    bool oldSoviet=soviet;
    ~ProfileGuard(){ab::active=profile;crossCountry=recipient;soviet=oldSoviet;}
};
void record(void *variant,const unsigned char *unit,const int *owner,const Rows *rows) noexcept{
    auto& b=*active;
    if(!b.valid)return;
    try{
        if(!variant || !owner || !rows || !unit){b.valid=false;return;}
        // Same definition and demand identity used by the game's positive
        // need check immediately before the subunit query. Never infer a
        // parent from an equipment suffix or from the technology tree.
        auto def=get<const void*>(variant,0x3f8);
        auto need=get<uintptr_t>(def,0x540);
        ProfileGuard restore;
        const auto *policy=cross::registry->select(*owner,tag) ? &ab::active->policy : nullptr;
        b.add({*owner,reinterpret_cast<uintptr_t>(unit),need},definitionId(def),*rows,policy);
    }catch(...){b.valid=false;}
}
void refreshPicker(void *model,Rows *rows,unsigned char flag,const void *options){
    const auto caller=reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image;
    bool watch=false;
    if(caller==refreshSite && model && rows && !active){
        try{watch=enabledPack() && cross::registry && tag && api.release;}
        catch(...){watch=false;}
    }
    Batch batch;
    {
        Scope scope(watch?&batch:nullptr);
        original(model,rows,flag,options);
    }
    if(!watch)return;
    Report r{};
    try{
        const auto selected=get<GameText>(model,0x1f8);
        if(selected.length==selected.view().size())r=batch.apply(*rows,selected.view(),api.release);
    }catch(...){logLine("division | collection failed, retained native rows");return;}
    static thread_local int remaining=100;
    static thread_local Report last{};
    if(remaining>0 && (remaining==100 || r.before!=last.before || r.removed!=last.removed ||
            r.hit!=last.hit || r.saved!=last.saved || r.merged!=last.merged || r.fallback!=last.fallback || r.checked!=last.checked)){
        --remaining;
        last=r;
        char line[256]{};
        std::snprintf(line,sizeof line,
            "division | checked=%d queries=%d groups=%d hit=%d before=%d imported=%d saved=%d removed=%d after=%d merged=%d fallback=%d",
            int(r.checked),batch.queries,r.groups,r.hit,r.before,r.imported,r.saved,r.removed,r.before-r.removed,r.merged,r.fallback);
        logLine(line);
    }
}
bool attachPicker(unsigned char *base){
    // In addition to the adapter's full executable digest check, verify
    // the wrapper, list consumer, nested query, need lookup and selection.
    auto fn=base+0xbf6690;
    if(std::memcmp(fn,"\x48\x83\xec\x48\x41\x0f\x10\x01\x48\x8b\xc1",11) ||
       std::memcmp(base+refreshSite-5,"\xe8\xef\xac\x3e\xff\x4c\x8d\xbe\x80\x00\x00\x00",12) ||
       std::memcmp(base+querySite-5,"\xe8\x33\xec\xff\xff\x80\xbd\xc8\x02\x00\x00",11) ||
       std::memcmp(base+0x19bfb3e,"\x49\x8d\x8f\x18\x03\x00\x00\x4d\x8b\x86\xf8\x03\x00\x00",14) ||
       std::memcmp(base+0x109a6d0,"\x4d\x8b\x88\x40\x05\x00\x00",7) ||
       std::memcmp(base+0xbf75e0,"\x48\x8d\x81\xf8\x01\x00\x00\xc3",8))return false;
    void *old=nullptr;
    if(MH_CreateHook(fn,reinterpret_cast<void*>(&refreshPicker),&old)!=MH_OK)return false;
    original=reinterpret_cast<Fill>(old);
    return MH_EnableHook(fn)==MH_OK;
}
}
