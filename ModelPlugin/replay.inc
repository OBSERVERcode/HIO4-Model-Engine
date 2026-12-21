// Only query rows and final draw order were recorded. Supply a synthetic
// unit and demand pointer for each single-battalion case, and the USA owner.
template<class T>T get(const void *p,size_t offset){
    T v{};
    if(p)std::memcpy(&v,static_cast<const unsigned char*>(p)+offset,sizeof v);
    return v;
}
void tag(int *id,const char *name){*id=string_view(name)=="USA"?1:0;}
// INSERT OBSERVER
int main(int argc,char **argv){
    assert(argc==4);
    logPath=argv[1];marker=argv[2];
    assert(enabledPack() && cross::registry);
    const string_view scenario=argv[3];
    const auto& usa=*cross::registry->byTag.at("USA");
    assert(usa.records.contains("modern_tank_chassis_9"));
    assert((usa.policy.mode==stock::Mode::off)==(scenario=="off"));
    assert(usa.policy.divisionFollow==(scenario!="division off"));
    if(scenario=="division off")assert(usa.policy.applies("modern_tank_chassis_9",true));
    auto originalProfile=ab::active;
    auto originalTag=crossCountry;
    std::ifstream stream("rows.txt");
    for(int test=0;test<3;++test){
        int count=0,owner=1;
        stream>>count;
        assert(count>0);
        unsigned char unit{};
        division::Batch batch;
        {
            division::Scope observe(&batch);
            for(int i=0;i<count;++i){
                std::string id;
                int n=0;
                stream>>id>>n;
                assert(n>0);
                std::vector<std::string> keys(n);
                std::vector<Row> input(n+1);
                for(int j=0;j<n;++j){
                    stream>>keys[j];
                    input[j+1].text.second=txt(keys[j]);
                }
                Rows rows{input.data(),n+1,n+1,&input};
                alignas(8) unsigned char variant[0x400]{},definition[0x548]{};
                const auto key=txt(id);
                const auto def=definition;
                const uintptr_t need=200;
                std::memcpy(definition+0x18,&key,sizeof key);
                std::memcpy(definition+0x540,&need,sizeof need);
                std::memcpy(variant+0x3f8,&def,sizeof def);
                division::record(variant,&unit,&owner,&rows);
                assert(ab::active==originalProfile && crossCountry==originalTag && rows.count==n+1);
            }
        }
        assert(!division::active);
        int n=0;
        stream>>n;
        std::vector<Row> data(n+1);
        std::vector<std::string> names(n);
        for(int i=0;i<n;++i){
            stream>>names[i];data[i+1].text.second=txt(names[i]);
        }
        int kept=0;
        stream>>kept;
        Rows rows{data.data(),n+1,n+1,&data};
        released=0;
        const auto report=batch.apply(rows,{},[](TextPair*){++released;});
        assert(report.checked && report.groups==1 && report.before==n);
        assert(report.removed==released && report.removed==n-kept && rows.count==kept+1);
        for(int i=1;i<=kept;++i){
            std::string expected;
            stream>>expected;
            assert(stream && rows.data[i].text.second.view()==expected);
        }
        std::cout<<"PASS division replay queries="<<count<<" rows="<<n<<" kept="<<kept<<" released="<<released<<"\n";
    }
}
