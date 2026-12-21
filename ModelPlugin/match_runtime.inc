// The native special row displays row.icon but normally binds a separate
// automatic Sprite to its button. Bind that button to the chosen visible DDS.
using DrawIcon=void(*)(void*,const match::IconRow*,const Sprite*,bool,const int64_t*);
DrawIcon nativeDrawIcon{};
void drawIcon(void *widget,const match::IconRow *row,const Sprite *fallback,bool selected,const int64_t *priority){
    const auto caller=reinterpret_cast<uintptr_t>(__builtin_return_address(0))-image;
    if(caller!=0x182e8d3 || !widget || !row || (row->weight==match::special && !fallback)){
        nativeDrawIcon(widget,row,fallback,selected,priority);
        return;
    }
    auto win=get<unsigned char*>(widget,0x20);
    if(!win || !icontitle::inList(get<match::IconRows>(win,0x8240),row)){
        nativeDrawIcon(widget,row,fallback,selected,priority);
        return;
    }
    const auto id=equipmentId(win+0x5070);
    const auto list=get<match::IconRows>(win,0x8240);
    
    auto observedDraw=[&](const match::IconRow &shown,const Sprite *binding,bool checked){
        trace::icon(id,list,row,shown,checked);
        nativeDrawIcon(widget,&shown,binding,checked,priority);
    };
    if(!owned(win+0x5070) || !enabledPack()){
        observedDraw(*row,fallback,selected);
        return;
    }
    if(row->weight!=match::special){
        const auto key=icontitle::keyForRow(linking::findGroup(id),*row);
        const bool named=icontitle::withTitle(ui,*row,key,[&](const match::IconRow &view){
            observedDraw(view,fallback,selected);
        });
        if(!named)observedDraw(*row,fallback,selected);
        static std::atomic<unsigned> samples{};
        if(samples++<450){
            char msg[512]{};
            std::snprintf(msg,sizeof msg,"icon-title | %s %s id=%.*s key=%.*s raw_weight=%lld",
                country(),named?"localized":key.empty()?"native":"missing",int(id.size()),id.empty()?"":id.data(),
                int(key.size()),key.empty()?"":key.data(),static_cast<long long>(row->weight));
            logLine(msg);
        }
        return;
    }
    if(list.data!=row){observedDraw(*row,fallback,selected);return;}
    bridge::onIcons(win,list,id);
    const auto *first=crossCountry?linking::defaultCard(linking::findGroup(id),get<Rows>(win,0x12190+0x58)):nullptr;
    const auto nativeIcon=crossCountry && cross::registry && !linking::findGroup(id)?
        cross::registry->inheritedTexture(id,get<Rows>(win+0x12190,0x58)):string_view{};
    const auto wanted=crossCountry?(first?first->texture:nativeIcon):match::targetFor(id);
    const Sprite *target=match::choose(list,row,wanted);
    if(!target){
        static std::atomic<unsigned> skips{};
        if(skips++<24){
            char msg[512]{};
            std::snprintf(msg,sizeof msg,"match | native id=%.*s rows=%d reason=%s",int(id.size()),id.empty()?"":id.data(),
                list.count,wanted.empty()?"no-target":"target-not-visible");
            logLine(msg);
        }
        observedDraw(*row,fallback,selected);
        return;
    }
    // Shallow, read-only view over native strings. Do not edit the database,
    // draft, saved variant, production or the priority and title of row zero.
    const auto before=row->icon.text.view();
    match::IconRow display=*row;
    display.icon=*target;
    const auto current=reinterpret_cast<const Sprite*>(win+0x8260)->text.view();
    observedDraw(display,target,selected && match::samePath(current,wanted));
    const auto *bound=reinterpret_cast<const Sprite*>(static_cast<unsigned char*>(widget)+0x5c8);
    const bool ok=bound->valid && match::samePath(bound->text.view(),wanted);
    static std::atomic<unsigned> boundCount{};
    if(boundCount++<120){
        char msg[800]{};
        std::snprintf(msg,sizeof msg,"match | %s id=%.*s preview=%.*s bound=%.*s",
            ok?"bound":"mismatch",int(id.size()),id.data(),int(std::min<size_t>(before.size(),240)),before.empty()?"":before.data(),
            int(wanted.size()),wanted.data());
        logLine(msg);
    }
}
bool attachMatch(unsigned char *base){
    if(std::memcmp(base+0x18291b0,"\x48\x89\x5c\x24\x18\x44\x88\x4c",8)!=0)return false;
    void *original=nullptr;
    auto status=MH_CreateHook(base+0x18291b0,reinterpret_cast<void*>(&drawIcon),&original);
    if(status!=MH_OK)return false;
    nativeDrawIcon=reinterpret_cast<DrawIcon>(original);
    return MH_EnableHook(base+0x18291b0)==MH_OK;
}
