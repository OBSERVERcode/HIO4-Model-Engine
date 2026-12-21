thread_local unsigned char* refreshing{};
void commitDefault(unsigned char*,const char*);
GameText& panelDefault(unsigned char* panel){
    return *reinterpret_cast<GameText*>(panel+0x90);
}
GameText& selection(unsigned char* panel){
    return *reinterpret_cast<GameText*>(panel+0x690);
}
bool syncDefault(unsigned char* panel,const Group* group,const Pair* card){
    if(!card)return false;
    // Native list refresh can skip copying the query result when rows compare equal.
    auto& preview=panelDefault(panel);
    if(preview.view()==card->entity)return true;
    logEvent("cache-before",group->id,preview.view(),{});
    using Assign=GameText*(*)(GameText*,const char*,size_t);
    if(!bindPreview(preview,*card,reinterpret_cast<Assign>(image+0x12b670)))return false;
    logEvent("cache-bound",group->id,preview.view(),{});
    if(!selection(panel).length)
        reinterpret_cast<void(*)(void*)>(image+0x1e5f140)(panel);
    return true;
}
