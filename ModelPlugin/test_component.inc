void testComponent(){
    using namespace hio4::linking;
    ab::Profile profile;
    ab::active=&profile;
    auto translate=api.translate;
    api.translate=[](GameText* t,const char* key,void*,int){
        *t=txt(string_view(key).find("plane")!=string_view::npos?"Su-25":"M1A1 Abrams");
        return t;
    };
    auto* panel=window+0x12190;
    Row rows[3]{};
    Rows list{rows,3,3,&rows};
    std::memcpy(panel+0x58,&list,sizeof list);
    auto* b=box;
    std::memcpy(window+0x10460,&b,sizeof b);
    originalRefresh=[](unsigned char*)->uintptr_t{
        setDraftText(box,txt("native airframe"));display=buffer;return 7;
    };
    for(bool plane:{true,false}){
        crossCountry=plane?"SOV":"FRA";
        auto id=plane?"small_plane_cas_airframe_11":"modern_tank_chassis_9";
        auto entity=plane?"H4M_H4X_SOV_m2ba163644eb17bdd_small_plane_cas_airframe_11_entity":
                          "H4M_H4X_USA_m3c5b8b1f54acc7b1_modern_tank_chassis_9_entity";
        profile.records[id].group={id,-1,-1,{{entity,"model.dds",0}}};
        auto* group=findGroup(id);
        auto* card=&group->cards.front();
        pickname::Expected want{};
        assert(want.decode(plane?"Su-25":"M1A1 Abrams"));
        for(bool blank:{true,false})for(bool manual:{false,true})for(unsigned age:{50u,1000u,30000u}){
            designer={};designer.blank=blank;designer.defaults=group;
            designer.role.begin(group,false);
            designer.mode=pickname::Mode::replace;
            panelDefault(panel)=rows[1].text.second=txt(manual?"other_entity":entity);
            rows[2].text.second=txt(manual?entity:"other_entity");
            selection(panel)=manual?txt(entity):GameText{};
            icon="user.dds";
            auto start=picks;
            setDraftText(box,txt("previous role"));
            updatePickName(window,group,entity,manual?nullptr:card);
            assert(designer.air.card==card && !designer.same.card);
            designer.air.started=GetTickCount64()-age;
            for(int i=0;i<3;++i){
                assert(refreshDesigner(window+0x28)==7);
                assert(designer.air.card==card && pickname::matches(editValue(box),want));
                assert(display.size==want.size && std::equal(want.values.begin(),want.values.begin()+want.size,display.values.begin()));
                assert(picks==start && icon=="user.dds");
            }
            auto* pending=beforeAirRefresh(window);
            assert(pending==card);
            selection(panel)=txt("other_entity");
            setDraftText(box,txt("another model"));
            afterAirRefresh(window,pending);
            assert(!pickname::matches(editValue(box),want));
            selection(panel)=manual?txt(entity):GameText{};
            setDraftText(box,txt("my design"));
            assert(!beforeAirRefresh(window) && !designer.air.card);
        }
    }
    api.translate=translate;ab::active=nullptr;designer={};
    std::cout<<"PASS 24 SOV/FRA component cases: 3 fills, default/manual, draft/saved, 50/1000/30000 ms, changed selection, edit and icon guards\n";
}
