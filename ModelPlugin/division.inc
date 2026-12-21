// Per refresh only. Native query strings are temporary. Keep owned keys until
// the final list exists, then compute all keep decisions before moving any rows.
namespace division {
constexpr uintptr_t refreshSite=0x180b9a1, querySite=0x19bfc5d;
struct Key {
    int owner;
    uintptr_t unit,need;
    auto asTuple() const {return std::tie(owner,unit,need);}
    bool operator<(const Key& rhs)const{return asTuple()<rhs.asTuple();}
};
struct Origin {
    bool imported{}, protect{};
};
struct Group {
    unsigned source{};
    std::map<std::string,Origin,std::less<>> keys;
};
struct Report {
    int merged{},fallback{};
    int before{},groups{},hit{},imported{},removed{},saved{};
    bool checked{};
};
struct Batch {
    selection::Batch screen;
    bool valid=true;
    int queries=0, total=0;
    std::map<Key,Group> groups;

    void add(Key k,string_view id,const Rows& rows,const stock::Policy* policy){
    if(selection::enabled()){
            if(!k.unit || !k.need || k.owner<=0){valid=false;return;}
            screen.add({k.owner,k.unit,k.need},id,rows,country());
            queries=screen.queries;
            return;
        }
        if(!valid)return;
        if(!k.unit || !k.need || k.owner<=0 || id.empty() || !sane(rows) ||
           ++queries>4096 || (total+=rows.count)>131072){valid=false;return;}
        auto &group=groups[k];
        const bool enabled=policy && policy->divisionFollow && policy->applies(id,true);
        const auto *cards=enabled?ab::group(id):nullptr;
        if(enabled)group.source=policy->source;
        for(int i=1;i<rows.count;++i){
            const auto name=rows.data[i].text.second.view();
            if(name.empty()){valid=false;return;}
            auto &entry=group.keys[std::string(name)];
            if(!enabled)entry.protect=true;
            else if(stock::member(cards,name) || stock::inherited(id,name))entry.imported=true;
        }
    }

    Report apply(Rows& rows,string_view selected,Release release)const{
    if(valid && selection::enabled()){
            const auto r=screen.apply(rows,selected,release,true);
            return {r.merged,r.fallback,r.before,r.groups,r.hit,r.imported,r.removed,r.saved,r.checked};
        }
        Report r{};
        if(!valid || !queries || !release || !sane(rows))return r;
        r.before=rows.count-1;
        struct Decision {bool hide{},keep{},imported{};};
        std::map<string_view,Decision> decisions;
        for(int i=1;i<rows.count;++i){
            auto key=rows.data[i].text.second.view();
            if(key.empty())return r;
            decisions.try_emplace(key);
        }
        for(const auto& item:groups){
            ++r.groups;
            const auto& g=item.second;
            // Only a registered alias still present in the final list can
            // authorize masking. A shared entity survives any unfiltered use.
            const bool hit=std::any_of(g.keys.begin(),g.keys.end(),[&](const auto& pair){
                return pair.second.imported && decisions.contains(pair.first);
            });
            r.hit+=hit;
            for(const auto& [name,origin]:g.keys){
                auto pos=decisions.find(name);
                if(pos==decisions.end())continue;
                auto& d=pos->second;
                const bool mask=g.source==4 || g.source==stock::patchOrStock ||
                                (stock::official(name)&g.source)!=0;
                d.imported|=origin.imported;
                if(!hit || origin.imported || origin.protect || !mask)d.keep=true;
                else d.hide=true;
            }
        }
        std::vector<unsigned char> drop(rows.count);
        for(int i=1;i<rows.count;++i){
            auto key=rows.data[i].text.second.view();
            const auto& d=decisions.at(key);
            r.imported+=d.imported;
            if(!d.hide || d.keep)continue;
            if(key==selected){++r.saved;continue;}
            drop[i]=1;
        }
        r.checked=true;
        if(!r.imported)return r;
        int dst=1;
        for(int i=1;i<rows.count;++i){
            if(drop[i])continue;
            if(dst!=i)std::swap(rows.data[dst],rows.data[i]);
            ++dst;
        }
        r.removed=rows.count-dst;
        while(rows.count>dst)release(&rows.data[--rows.count].text);
        return r;
    }
};
}
