int released=0;
void testDivision(string_view id){
    using namespace division;
    const auto entity=ab::group(id)->cards.front().entity;
    constexpr auto old="native_entity",other="shared_entity";
    auto policy=ab::active->policy;
    policy.mode=stock::Mode::imported;
    policy.source=4;
    constexpr Key k{1,100,200};
    const auto release=[](TextPair*){++released;};
    for(int scenario=0;scenario<14;++scenario){
        Batch batch;
        Row a[3]{},b[3]{},out[6]{};
        Rows tier{a,3,3,a},zero{b,3,3,b},list{out,6,5,out};
        a[1].text.second=txt(entity);
        a[2].text.second=txt(old);
        b[1].text.second=txt("tier0");
        b[2].text.second=txt(other);
        if(scenario==8)a[1].text.second=txt("H4F_USA_wheeled_tank_chassis_3_0123456789abcdef_entity");
        if(scenario==9)a[1].text.second=txt("H4F_SOV_wheeled_tank_chassis_3_0123456789abcdef_entity");
        if(scenario==10)a[1].text.second=txt("H4F_USA_wheeled_tank_chassis_2_0123456789abcdef_entity");
        out[1]=a[2];out[2]=b[1];out[3]=a[1];out[4]=b[2];
        out[3].priority=77;
        if(scenario==1)out[3].text.second=txt("unknown");
        if(scenario==2)tier.capacity=1;
        if(scenario==11)out[4].text.second=txt("unseen_entity");
        if(scenario==12)list.capacity=3;
        if(scenario==13)policy.mode=stock::Mode::off;
        batch.add(k,id,tier,&policy);
        batch.add(k,"wheeled_tank_chassis_0",zero,&policy);
        if(scenario>=4 && scenario<=7){
            auto second=k;
            if(scenario==4)++second.owner;
            if(scenario==5)++second.unit;
            if(scenario==6)++second.need;
            batch.add(second,"another_equipment",zero,scenario==7?nullptr:&policy);
        }
        released=0;
        auto r=batch.apply(list,scenario==3?old:"",release);
        const int expected[]={3,0,0,2,1,1,1,1,3,0,0,2,0,0};
        assert(r.removed==expected[scenario] && released==r.removed && list.count==5-r.removed);
        assert(!out[0].text.second.length);
        if(scenario==0 || scenario==8)assert(out[1].priority==77 && out[1].text.second.view()==a[1].text.second.view());
        if(scenario==3)assert(r.saved==1 && out[1].text.second.view()==old);
        if(scenario==11)assert(out[2].text.second.view()=="unseen_entity");
    }
    std::cout<<"PASS division 14 isolation, visible hit, inheritance, selection, lifetime cases\n";
}
