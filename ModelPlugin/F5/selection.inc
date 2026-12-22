// Both UI consumers use the same temporary selection. Decisions are made
// before touching any game strings. The division caller supplies actual
// (country, subunit, need) keys. A designer query is one independent group.
namespace selection {
inline bool enabled(){return cross::registry && cross::registry->selection.enabled;}
struct RowUse {bool exempt{},allowed{}; std::string equipment; std::set<size_t> matches; std::string token;};
using Group=std::map<std::string,RowUse,std::less<>>;
using Partition=std::tuple<int,uintptr_t,uintptr_t>;
struct Result {
    int before{},groups{},hit{},imported{},removed{},saved{},merged{},fallback{};
    bool checked{};
};
struct Batch {
    bool valid=true;
    int queries{},total{};
    std::map<Partition,Group> uses;
    void add(Partition key,string_view id,const Rows& rows,string_view recipient){
        if(!valid)return;
        if(!sane(rows) || id.empty() || ++queries>4096 || (total+=rows.count)>131072){
            valid=false;return;
        }
        auto& group=uses[key];
        const auto& policy=cross::registry->selection;
        const bool exempt=std::any_of(policy.sources.begin(),policy.sources.end(),
            [&](const auto& source){return !source.permits(id);});
        for(int i=1;i<rows.count;++i){
            auto name=rows.data[i].text.second.view();
            if(name.empty()){valid=false;return;}
            auto& use=group[std::string(name)];
            for(size_t n=0;n<policy.sources.size();++n)
                if(!exempt && policy.sources[n].find(recipient,id,name))use.matches.insert(n);
            use.exempt|=exempt;
            if(auto token=policy.find(recipient,id,name)){
                if(use.allowed && use.token!=*token)use.token="-";
                else use.token=*token;
                use.equipment=std::string(id);
                use.allowed=true;
            }
        }
    }
    Result apply(Rows& rows,string_view saved,Release release,bool division)const{
        Result out;
        if(!valid || !queries || !sane(rows) || !release)return out;
        const auto& policy=cross::registry->selection;
        struct Vote {
            int uses{};
            bool keep{},allowed{},hide{};
            string_view equipment{};
            const std::string* token{};
            int group{};
        };
        std::map<string_view,Vote> visible;
        out.before=rows.count-1;
        for(int i=1;i<rows.count;++i){
            auto name=rows.data[i].text.second.view();
            if(name.empty())return out;
            visible.try_emplace(name);
        }
        for(const auto& pair:uses){
            ++out.groups;
            const auto& group=pair.second;
            std::set<size_t> matches;
            for(const auto& [name,use]:group)
                if(!use.exempt && visible.contains(name))matches.insert(use.matches.begin(),use.matches.end());
            auto hidden=[&](string_view name){
                for(size_t n=0;n<policy.sources.size();++n){
                    const auto& rule=policy.sources[n];
                    if((rule.all || matches.contains(n)) && rule.hidden.contains(name))return true;
                }
                return false;
            };
            bool hit=false,survivor=false,any=false;
            for(const auto& [name,use]:group){
                if(!visible.contains(name))continue;
                any=true;
                hit|=use.allowed && !use.exempt;
                survivor|=use.allowed || !hidden(name);
            }
            out.hit+=hit;
            const bool filter=policy.all || hit;
            if(filter && any && !survivor)++out.fallback;
            for(const auto& [name,use]:group){
                auto it=visible.find(name);
                if(it==visible.end())continue;
                auto& v=it->second;
                ++v.uses;
                if(use.allowed){
                    v.allowed=true;
                    v.group=out.groups;
                    v.equipment=use.equipment;
                    if(use.token!="-")v.token=&use.token;
                }
                if(use.exempt || !filter || !survivor || use.allowed || !hidden(name))v.keep=true;
                else v.hide=true;
            }
        }
        std::vector<unsigned char> drop(rows.count);
        std::map<std::pair<int,string_view>,int> first;
        for(int i=1;i<rows.count;++i){
            auto name=rows.data[i].text.second.view();
            auto& v=visible.at(name);
            out.imported+=v.allowed;
            if(v.hide && !v.keep){
                if(saved==name)++out.saved;
                else drop[i]=1;
            }else if(division && v.uses==1 && v.token){
                auto [it,fresh]=first.try_emplace(std::make_pair(v.group,string_view(*v.token)),i);
                if(!fresh){
                    if(name==saved){
                        drop[it->second]=1;
                        it->second=i;
                        ++out.saved;
                    }else drop[i]=1;
                    ++out.merged;
                }
            }
        }
        // Duplicate parents across works only compete within the same exact
        // equipment and unit need. Eligibility is determined by native rows.
        std::map<std::tuple<int,string_view,string_view>,int> winners;
        for(int i=1;i<rows.count;++i){
            if(drop[i])continue;
            auto key=rows.data[i].text.second.view();
            const auto& vote=visible.at(key);
            if(!vote.allowed || vote.uses!=1 || vote.equipment.empty())continue;
            auto it=policy.parents.find(key);
            if(it==policy.parents.end())continue;
            auto& best=winners[{vote.group,vote.equipment,it->second}];
            if(!best){best=i;continue;}
            auto prev=rows.data[best].text.second.view();
            if(key==saved || (prev!=saved && policy.priority.find(key)->second>policy.priority.find(prev)->second)){
                drop[best]=1;best=i;
            }else drop[i]=1;
            ++out.merged;
        }
        out.checked=true;
        int dst=1;
        for(int i=1;i<rows.count;++i){
            if(drop[i])continue;
            if(dst!=i)std::swap(rows.data[dst],rows.data[i]);
            ++dst;
        }
        out.removed=rows.count-dst;
        while(rows.count>dst)release(&rows.data[--rows.count].text);
        return out;
    }
};
inline stock::Report designer(string_view id,Rows& rows,string_view saved,Release release){
    Batch b;
    b.add({1,1,1},id,rows,country());
    auto r=b.apply(rows,saved,release,false);
    if(r.checked && r.imported && ab::group(id) && rows.count>2){
        // Only visible, eligible works compete. Native order wins ties.
        for(int i=2;i<rows.count;++i){
            for(int j=i;j>1 && ab::rank(rows.data[j].text.second.view())>
                    ab::rank(rows.data[j-1].text.second.view());--j)
                std::swap(rows.data[j],rows.data[j-1]);
        }
    }
    return {r.before,r.imported,r.removed,r.before-r.imported,r.checked && !r.fallback && (r.hit>0 || cross::registry->selection.all)};
}
}
