// Only process the designer's borrowed, temporary list of pools. Never change a pool.
namespace iconMask {
struct Official {string_view key;unsigned sources;};
inline constexpr Official index[]={
#include "stock_icons.inc"
};
inline unsigned origin(string_view key){
    if(key.empty())return 0;
    auto it=std::lower_bound(std::begin(index),std::end(index),key,[](const Official &a,string_view b){return a.key<b;});
    return it!=std::end(index) && it->key==key ? it->sources : 0;
}
struct Report {int before{},imported{},removed{},unknown{},pools{};bool applied{};};
inline bool belongs(const linking::Group *g,const Sprite &s){
    if(g && s.kind==1 && crossCountry && cross::registry && cross::registry->productionIcon(crossCountry,g->id,s.text.view()))return true;
    if(g && s.kind==1)for(auto &p:g->cards)if(match::samePath(s.text.view(),p.texture))return true;
    return false;
}
inline Report filter(PoolList *list,string_view id,const stock::Policy &policy,int modelStatus,string_view inherited={}){
    Report r{};
    if(!list || !list->data || list->count<1 || list->capacity<list->count || list->count>4096 || id.empty())return r;
    const auto *group=linking::findGroup(id);
    const bool strict=policy.source==stock::patchOrStock;
    if((strict || policy.source==4) && group)for(auto &card:group->cards)if(card.texture.empty())return r;
    const bool usePatch=strict && group && modelStatus!=0 &&
        std::any_of(group->cards.begin(),group->cards.end(),[](const auto &card){return !card.texture.empty();});
    // With managed filtering, require a clean pool before excluding a mixed one.
    // In official-only mode retain all third-party and mixed pools.
    bool hide[4096]{};
    for(int i=0;i<list->count;i++){
        const auto *pool=list->data[i].pool;
        if(!pool)return {};
        const auto count=get<int>(pool,0xa4);
        const auto capacity=get<int>(pool,0xa0);
        if(!count)continue;
        auto *icons=get<const Sprite*>(pool,0x98);
        if(!icons || count<0 || count>capacity || count>4096 || r.before+count>65536)return {};
        r.before+=count;
        if(strict){
            // The game owns these pools. Exclude a mixed pool as a whole; never
            // mutate shared data, including another country's fallback pools.
            bool keep=true;
            for(int j=0;j<count;++j){
                const auto &s=icons[j];
                if(usePatch){
                    if(!belongs(group,s))keep=false;
                }else if(!origin(s.text.view())){keep=false;++r.unknown;}
            }
            if(usePatch && keep){
                // Our export writes one weighted icon per pool. If UTT also
                // offers the same DDS, prefer the exported weight, falling back to one approved DDS.
                keep=count==1;
                if(keep){
                    for(int k=0;k<i;++k){
                        if(hide[k])continue;
                        const auto *prior=list->data[k].pool;
                        if(get<int>(prior,0xa4)!=1)continue;
                        const Sprite *old=get<const Sprite*>(prior,0x98);
                        if(!match::samePath(old->text.view(),icons->text.view()))continue;
                        if(isImported(pool) && !isImported(prior)){hide[k]=true;--r.imported;}
                        else keep=false;
                        break;
                    }
                    if(keep)++r.imported;
                }
            }
            hide[i]=!keep;
            continue;
        }
        bool official=true;
        int matched=0;
        for(int j=0;j<count;j++){
            const auto &s=icons[j];
            if(belongs(group,s) || (!inherited.empty() && s.kind==1 &&
               match::samePath(s.text.view(),inherited))){++matched;official=false;continue;}
            unsigned src=origin(s.text.view());
            if(!src)++r.unknown;
            if(policy.source!=4 && !(src & policy.source))official=false;
        }
        if(policy.source==4){
            hide[i]=matched!=count;
            if(!hide[i])r.imported+=matched;
        }else{
            hide[i]=official;
            r.imported+=matched;
        }
    }
    // A prior live model query for the same draft wins. On early redraws the
    // current group's own registered icon is the import signal.
    r.applied=policy.icons && (policy.source!=4 || r.imported>0) && policy.applies(id,modelStatus>=0 ? modelStatus>0 : r.imported>0);
    if(!r.applied)return r;
    int dst=0;
    for(int i=0;i<list->count;i++){
        if(hide[i]){
            r.removed+=get<int>(list->data[i].pool,0xa4);
            ++r.pools;
            continue;
        }
        if(dst!=i)list->data[dst]=list->data[i];
        ++dst;
    }
    list->count=dst;
    return r;
}
}
