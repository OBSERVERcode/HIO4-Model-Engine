int main(int argc,char** argv){
    assert(argc==4);
    logPath=argv[1];marker=argv[2];
    const string_view test=argv[3];
    if(test=="invalid"){assert(!enabledPack());return 0;}
    assert(enabledPack() && selection::enabled());
    auto choose=[](int n){
        return cross::registry->select(n,[](int* id,const char* name){
            *id=string_view(name)=="USA"?1:string_view(name)=="CAN"?2:0;
        });
    };
    assert(choose(1));
    const int expected[][4]={{16,42,53,23},{10,44,69,35},{104,108,16,12},
        {56,82,53,23},{150,180,69,35},{10,44,69,35}};
    int row=test=="installed"?0:test=="both"?1:test=="official"?2:test=="noMerge"?3:test=="off"?4:5;
    auto release=[](TextPair*){++released;};
    std::ifstream input("rows.txt");
    std::cout<<"B-2f "<<test<<std::endl;
    for(int t=0;t<4;++t){
        int count=0;input>>count;
        assert(count>0);
        division::Batch batch;
        for(int i=0;i<count;++i){
            std::string id;
            int need=0,n=0;input>>id>>need>>n;
            assert(n>0);
            std::vector<std::string> keys(n);
            std::vector<Row> data(n+1);
            for(int j=0;j<n;++j){input>>keys[j];data[j+1].text.second=txt(keys[j]);}
            Rows list{data.data(),n+1,n+1,&data};
            batch.add({1,uintptr_t(need),uintptr_t(need)},id,list,&ab::active->policy);
            if(test=="installed"){
                auto result=selection::designer(id,list,{},release);
                assert(list.count>=2 && !data[0].text.second.length && result.removed==n+1-list.count);
                for(int j=1;j<list.count;++j){
                    auto name=data[j].text.second.view();
                    assert(!cross::registry->selection.hidden.contains(name) ||
                           cross::registry->selection.find("USA",id,name));
                }
            }
        }
        int n=0;input>>n;
        assert(n>0);
        std::vector<std::string> names(n);
        for(auto& name:names)input>>name;
        assert(input);
        for(int selected=-1;selected<(test=="installed"?n:0);++selected){
            std::vector<Row> out(n+1);
            for(int i=0;i<n;++i)out[i+1].text.second=txt(names[i]);
            Rows list{out.data(),n+1,n+1,&out};
            released=0;
            string_view saved=selected<0?string_view{}:string_view(names[selected]);
            const auto result=batch.apply(list,saved,release);
            const int kept=list.count-1;
            if(selected<0)std::cout<<n<<" -> "<<kept<<" merged="<<result.merged<<" fallback="<<result.fallback<<std::endl;
            assert(result.checked && released==n-kept && !out[0].text.second.length);
            assert(kept==expected[row][t]+(selected>=0 && cross::registry->selection.hidden.contains(saved)?1:0));
            if(selected>=0)assert(std::any_of(out.begin()+1,out.begin()+list.count,[&](auto& r){return r.text.second.view()==saved;}));
        }
    }
    if(test=="installed"){
        assert(choose(2));
        const auto& rules=cross::registry->selection;
        const auto direct="usa_m1a1_abrams_entity";
        assert(rules.hidden.contains(direct));
        auto id="modern_tank_chassis_8";
        const auto parent=rules.find("CAN",id,direct);
        assert(parent && *parent!="-");
        auto child="H4F_CAN_modern_tank_chassis_9_35a21fed5d6c8368_entity";
        auto next="modern_tank_chassis_9";
        const auto copy=rules.find("CAN",next,child);
        assert(copy && *copy==*parent);
        Row d[4]{};Rows list{d,4,3,d};
        d[1].text.second=txt(direct);d[2].text.second=txt("unknown_entity");
        assert(!selection::designer(id,list,{},release).removed && list.count==3);
        division::Batch b;
        b.add({2,1,1},id,list,&ab::active->policy);
        d[1].text.second=txt(child);
        b.add({2,1,1},next,list,&ab::active->policy);
        d[3].text.second=txt(direct);list.count=4;
        assert(b.apply(list,direct,release).merged==1 && list.count==3);
        assert(d[1].text.second.view()=="unknown_entity" && d[2].text.second.view()==direct);
    }
    std::cout<<"PASS "<<test<<std::endl;
}
