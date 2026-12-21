// Match only imported singleton icon pools in the automatic selector's transient list.
// The model and interactive icon list builders have separate callers.
struct Signature {string_view path; int64_t fixed;};
constexpr Signature signatures[]={
#include "auto_icons.inc"
};
struct Entry{void *pool;uint64_t one,two;};
struct PoolList{Entry *data;int capacity,count;};
static_assert(sizeof(Entry)==24 && offsetof(PoolList,count)==12);
bool isImported(const void *pool){
    if(get<int>(pool,0xa4)!=1)return false;
    const int count=get<int>(pool,0x6c);
    const auto *weights=get<const int64_t*>(pool,0x60);
    if(!weights || count<1 || count>3 || weights[0]<1000000 || weights[0]>3000000)return false;
    const auto *sprite=get<const Sprite*>(pool,0x98);
    if(!sprite || sprite->kind!=1)return false;
    const auto path=sprite->text.view();
    if(path.empty())return false;
    if(ab::active)return ab::signature(path,weights[0]);
    auto it=std::lower_bound(std::begin(signatures),std::end(signatures),path,
        [](const Signature &s,string_view p){return s.path<p;});
    for(;it!=std::end(signatures) && it->path==path;++it){
        if(weights[0]>=it->fixed-1 && weights[0]<=it->fixed+1)return true;
    }
    return false;
}
int filterPools(PoolList *scratch){
    if(!scratch || !scratch->data || scratch->count<1 || scratch->count>scratch->capacity || scratch->count>4096)return 0;
    int kept=0;
    for(int i=0;i<scratch->count;++i){
        if(isImported(scratch->data[i].pool))continue;
        if(kept!=i)scratch->data[kept]=scratch->data[i];
        ++kept;
    }
    const int removed=scratch->count-kept;
    if(removed)scratch->count=kept;
    return removed;
}
