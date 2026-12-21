void testInitial(){
    crossCountry="USA";
    auto* panel=window+0x12190;
    auto* b=box;
    std::memcpy(window+0x10460,&b,sizeof b);
    ab::Profile sample;
    constexpr auto id="modern_tank_chassis_7";
    sample.records[id].group={id,-1,-1,{{"H4M_D2_USA_B92AE339CF8A15_entity","hidden.dds",0},
                                       {"H4M_H4X_USA_m1_modern_tank_chassis_7_entity","visible.dds",1}}};
    ab::active=&sample;
    auto* g=findGroup("modern_tank_chassis_7");
    assert(g && g->cards.size()>=2);
    Row rows[2]{};
    Rows list{rows,2,2,&rows};
    std::memcpy(panel+0x58,&list,sizeof list);
    auto reset=[&](){
        designer={};designer.defaults=g;
        designer.mode=pickname::Mode::protect;
        track.clear();renders=0;
        panelDefault(panel)=rows[1].text.second=txt(g->cards[1].entity);
        selection(panel)={};
        setDraftText(box,txt("现代坦克1980"));
        display=buffer;
    };
    for(bool first:{true,false}){
        reset();
        initialName(window,first);
        assert(!renders);
        initialName(window,!first);
        pickname::Expected expected{};
        assert(expected.decode("M1 埃勃拉姆斯") && pickname::matches(editValue(box),expected));
        assert(renders==1 && track.canChange(box,editValue(box)));
        setDraftText(box,txt("玩家手写"));
        initialName(window,true);initialName(window,false);
        assert(renders==1 && !track.canChange(box,editValue(box)));
    }
    for(int i=0;i<8;++i){
        reset();
        if(i==0)designer.blank=false;
        if(i==1)designer.mode=pickname::Mode::off;
        if(i==2)selection(panel)=txt(g->cards[0].entity);
        if(i==3)panelDefault(panel)=txt("unmanaged_entity");
        if(i==4)rows[1].text.second=txt("unmanaged_entity");
        initialName(window,true);
        if(i==5)setDraftText(box,txt("自定义名称"));
        if(i==6)designer.initial.cancel();
        if(i==7)designer.defaults=findGroup("modern_tank_artillery_chassis_7");
        initialName(window,false);
        assert(renders==0);
    }
    reset();
    designer.mode=pickname::Mode::replace;
    initialName(window,true);initialName(window,false);
    assert(renders==1);
    constexpr auto fighter="small_plane_airframe_8",cas="small_plane_cas_airframe_8";
    sample.records[fighter].group={fighter,-1,-1,{{"H4M_H4X_USA_m1_small_plane_airframe_8_entity","shared.dds",0}}};
    sample.records[cas].group={cas,-1,-1,{{"H4M_H4X_USA_m2_small_plane_cas_airframe_8_entity","shared.dds",0}}};
    designer={};
    designer.defaults=findGroup(fighter);
    designer.role.begin(designer.defaults,false);
    originalRefresh=[](unsigned char*)->uintptr_t{
        setDraftText(box,txt("机身名称"));
        display=buffer;
        return 7;
    };
    for(auto role:{cas,fighter,cas}){
        auto* next=findGroup(role);
        assert(next && designer.role.observe(next,false));
        designer.defaults=next;
        designer.commit.pending=next;
        const auto* card=&next->cards.front();
        panelDefault(panel)=rows[1].text.second=txt(card->entity);
        selection(panel)={};
        const auto before=renders;
        assert(refreshDesigner(window+0x28)==7 && renders==before+1);
        assert(designer.air.card==card && icon=="shared.dds");
        assert(refreshDesigner(window+0x28)==7 && renders==before+2 && designer.air.card==card);
        setDraftText(box,txt("旧定位"));
        updatePickName(window,next,card->entity,card);
        setDraftText(box,txt("旧定位"));
        auto* pending=beforeAirRefresh(window);
        assert(pending==card);
        afterAirRefresh(window,pending);
        assert(renders==before+4 && designer.air.card==card);
        updatePickName(window,next,card->entity,card);
        setDraftText(box,txt("自定义名称"));
        assert(!beforeAirRefresh(window) && !designer.air.card);
    }
    std::cout<<"PASS aircraft role defaults, native prefill replay and manual name guard\n";
    ab::active=nullptr;
    std::cout<<"PASS B-2 initial title: prefill/list order, visible second card, protection and cancellation\n";
}
