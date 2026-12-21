void testSame(){
    ab::Profile sample;
    ab::active=&sample;
    crossCountry="USA";
    auto* panel=window+0x12190;
    Row rows[2]{};
    Rows list{rows,2,2,&rows};
    std::memcpy(panel+0x58,&list,sizeof list);
    auto* b=box;
    std::memcpy(window+0x10460,&b,sizeof b);
    auto translate=api.translate;
    api.translate=[](GameText* t,const char* key,void*,int){
        *t=txt(string_view(key).find("plane")!=string_view::npos?"F-16C Block 50":"M1 埃勃拉姆斯");
        return t;
    };
    for(bool plane:{false,true}){
        auto id=plane?"small_plane_airframe_11":"modern_tank_chassis_7";
        auto alias=plane?"H4M_H4X_USA_f16_small_plane_airframe_11_entity":"H4M_H4X_USA_m1_modern_tank_chassis_7_entity";
        sample.records[id].group={id,-1,-1,{{alias,"primary.dds",0}}};
        auto* g=findGroup(id);
        auto native=plane?"轻型机架1990":"现代坦克1980";
        pickname::Expected expected{};
        assert(expected.decode(plane?"F-16C Block 50":"M1 埃勃拉姆斯"));
        for(auto mode:{pickname::Mode::replace,pickname::Mode::protect}){
            designer={};designer.defaults=g;designer.mode=mode;
            designer.role.begin(g,false);
            selection(panel)={};
            panelDefault(panel)=rows[1].text.second=txt(alias);
            setDraftText(box,txt(native));
            const int start=picks;
            initialName(window,plane);
            initialName(window,!plane);
            assert(picks==start+1 && stillDefault(window) && icon=="primary.dds");
            assert(pickname::matches(editValue(box),expected));
            assert(!designer.role.observe(g,false));
            icon="manual.dds";
            originalRefresh=[](unsigned char*)->uintptr_t{
                setDraftText(box,txt(designer.defaults->id.starts_with("small")?"轻型机架1990":"现代坦克1980"));
                return 13;
            };
            // Two same-role refreshes and a native list rebuild without changing role.
            for(int i=0;i<2;++i){
                assert(refreshDesigner(window+0x28)==13);
                assert(pickname::matches(editValue(box),expected));
                const int count=renders;
                followTitle(window,"steady");
                assert(count==renders && picks==start+1 && icon=="manual.dds");
            }
            setDraftText(box,txt(native));
            followTitle(window,"same-list");
            assert(pickname::matches(editValue(box),expected));
            const int count=renders;
            selection(panel)=txt("manual_entity");
            setDraftText(box,txt(native));
            followTitle(window,"manual");
            assert(count==renders);
            selection(panel)={};
            setDraftText(box,txt("B2-US-01"));
            guardTitle(window);
            followTitle(window,"edited");
            assert(!designer.same.card && count==renders);
            setDraftText(box,txt(native));
            followTitle(window,"later");
            assert(count==renders);
        }
    }
    designer={};ab::active=nullptr;api.translate=translate;
    std::cout<<"PASS first default pick, same-role tank and fighter, manual icon and edit guards\n";
}
