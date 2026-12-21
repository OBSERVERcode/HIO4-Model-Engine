void testRolePool(){
    constexpr auto tank="modern_tank_chassis_9", arty="modern_tank_artillery_chassis_9";
    constexpr auto alias="H4F_CAN_modern_tank_chassis_9_35a21fed5d6c8368_entity";
    crossCountry="CAN";
    Row values[4]{};
    Rows r{values,4,2,&values};
    values[1].text.second=txt(alias);
    int static freed;
    auto release=[](TextPair*){++freed;};
    cross::Registry registry;
    registry.inheritedIcons.emplace(alias,"gfx/abrams.dds");
    assert(!stock::isolate(tank,r,release));
    assert(registry.inheritedTexture(tank,r)=="gfx/abrams.dds");
    assert(registry.inheritedTexture(arty,r).empty());
    crossCountry="FRA";
    assert(registry.inheritedTexture(tank,r).empty());
    crossCountry="CAN";
    values[2].text.second=txt("native_arty_entity");
    values[3].text.second=txt("H4M_H4X_USA_m1_modern_tank_chassis_9_entity");
    r.count=4;
    assert(stock::isolate(arty,r,release)==2 && freed==2);
    assert(r.count==2 && values[1].text.second.view()=="native_arty_entity");
    assert(!stock::isolate(arty,r,release));
    values[1].text.second=txt(alias);
    assert(stock::isolate(arty,r,release)==1 && r.count==1 && !values[0].text.second.length);

    ab::Profile profile;
    ab::active=&profile;
    crossCountry="SOV";
    auto id="small_plane_cas_airframe_11";
    auto entity="H4M_H4X_SOV_m2ba163644eb17bdd_small_plane_cas_airframe_11_entity";
    profile.records[id].group={id,-1,-1,{{entity,"su25.dds",0}}};
    auto* group=findGroup(id);
    auto* panel=window+0x12190;
    r.count=2;values[1].text.second=panelDefault(panel)=txt(entity);
    std::memcpy(panel+0x58,&r,sizeof r);
    selection(panel)={};
    auto* b=box;
    std::memcpy(window+0x10460,&b,sizeof b);
    designer={};designer.blank=false;designer.defaults=group;
    designer.role.begin(group,false);
    designer.mode=pickname::Mode::replace;
    auto old=api.translate;
    api.translate=[](GameText* t,const char*,void*,int){*t=txt("Su-25");return t;};
    originalRefresh=[](unsigned char*)->uintptr_t{
        setDraftText(box,txt("Su-27"));display=buffer;return 7;
    };
    setDraftText(box,txt("Su-27"));
    updatePickName(window,group,entity,&group->cards.front());
    designer.air.started=0;
    pickname::Expected want{};
    assert(want.decode("Su-25"));
    for(int i=0;i<3;++i){
        assert(refreshDesigner(window+0x28)==7);
        assert(pickname::matches(editValue(box),want));
        assert(designer.air.card && display.size==want.size);
        assert(std::equal(want.values.begin(),want.values.begin()+want.size,display.values.begin()));
    }
    setDraftText(box,txt("my design"));
    assert(!beforeAirRefresh(window) && !designer.air.card);
    api.translate=old;
    ab::active=nullptr;
    designer={};
    std::cout<<"PASS native role isolation, icon identity, saved Su-25 repeated prefill and hand edit\n";
}
