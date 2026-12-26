#include <tuple>
#include "ab.hpp"
#include "checkbox.hpp"
#include "icon_title.hpp"
#include <cassert>
#include <iostream>
using namespace hio4;
using namespace upgrade;
#include "selection.inc"
#include "division.inc"
GameText txt(string_view s){GameText v{};v.external=s.data();v.length=s.size();v.capacity=256;return v;}


// Same original E1 queries replayed through B-2f, with only the new aliases translated.
void divisionReplay(const std::filesystem::path& file){
    std::ifstream stream(file);
    if(!stream)return;
    for(int expected:{16,42,53,23}){
        int nq=0;stream>>nq;
        assert(nq>0);
        division::Batch batch;
        for(int n=0;n<nq;++n){
            std::string eq;
            int need=0,count=0;
            stream>>eq>>need>>count;
            assert(count>0);
            std::vector<Row> data(count+1);
            std::vector<std::string> names(count);
            for(int j=0;j<count;++j){
                stream>>names[j];
                data[j+1].text.second=txt(names[j]);
            }
            Rows rows{data.data(),count+1,count+1,&data};
            batch.add({1,uintptr_t(need),uintptr_t(need)},eq,rows,&ab::active->policy);
        }
        int count=0;stream>>count;
        std::vector<std::string> names(count);
        for(auto& name:names)stream>>name;
        assert(stream && count>0);
        for(int save=-1;save<count;++save){
            std::vector<Row> data(count+1);
            for(int i=0;i<count;++i)data[i+1].text.second=txt(names[i]);
            Rows rows{data.data(),count+1,count+1,&data};
            string_view saved=save<0?string_view{}:names[save];
            auto result=batch.apply(rows,saved,[](TextPair*){});
            assert(result.checked && !result.fallback);
            if(save<0){
                std::cout<<"division "<<count<<" -> "<<rows.count-1<<std::endl;
                assert(rows.count==expected+1);
            }else assert(std::any_of(data.begin()+1,data.begin()+rows.count,
                [&](const auto& row){return row.text.second.view()==saved;}));
        }
    }
}
int main(int argc,char** argv){
    if(argc==1){
    cross::registry=std::make_unique<cross::Registry>();
    auto& policy=cross::registry->selection;
    policy.enabled=true;
    policy.sources.resize(2);
    auto& a=policy.sources[0];
    auto& b=policy.sources[1];
    a.scoped=true;
    a.equipment.insert("late");
    for(auto id:{"early","late","infantry"}){
        a.allow["USA"][id]["import"]="-";
        policy.allow["USA"][id]["import"]="-";
    }
    a.hidden.insert("host");
    b.hidden.insert("stock");
    b.all=policy.all=true;
    auto check=[&](string_view id,bool imported,bool mix,string_view saved,bool division,
                   bool host,bool stock){
        std::vector<Row> data(5);
        Rows rows{data.data(),5,1,data.data()};
        for(auto name:{"host","stock","unknown","import"}){
            if(!imported && string_view(name)=="import")continue;
            rows.data[rows.count++].text.second=txt(name);
        }
        selection::Batch screen;
        screen.add({1,1,1},id,rows,"USA");
        if(mix)screen.add({1,1,1},"infantry",rows,"USA");
        auto result=screen.apply(rows,saved,[](TextPair*){},division);
        auto has=[&](string_view name){
            return std::any_of(data.begin()+1,data.begin()+rows.count,
                [&](const auto& r){return r.text.second.view()==name;});
        };
        assert(result.checked && has("unknown") && has("import")==imported);
        assert(has("host")==host && has("stock")==stock);
    };
    for(bool division:{true,false}){
        check("early",true,false,{},division,true,true);
        check("infantry",true,false,{},division,true,true);
        check("infantry",false,false,{},division,true,true);
        check("late",true,false,{},division,false,false);
        check("late",false,false,{},division,true,false);
        check("late",true,false,"host",division,true,false);
        check("late",true,true,{},division,true,true);
    }
    b.all=policy.all=false;
    check("late",false,false,{},true,true,true);
    b.scoped=true;
    check("late",true,false,{},true,true,true);
    std::cout<<"PASS F5 tier gates, category veto, mixed division, imports, saved and unknown models\n";
    return 0;
}

    assert(argc==4);
    static_assert(workshop::platform("modern_tank_chassis"));
    static_assert(workshop::platform("small_plane_airframe"));
    static_assert(workshop::platform("ship_hull_light"));
    static_assert(!workshop::platform("mechanized_equipment"));
    auto log=[](const std::string& line){std::cout<<line<<std::endl;};
    std::filesystem::path home=argv[1];
    cross::registry=workshop::discover(home,log,home/"workshop");
    auto expected=std::stoul(argv[2]);
    if(!expected){assert(!cross::registry);return 0;}
    assert(cross::registry && cross::registry->selection.sources.size()==expected);
    assert(cross::registry->select(1,[](int* dst,const char* tag){if(string_view(tag)=="USA")*dst=1;}));
    if(std::filesystem::is_regular_file(home/"rows.txt")){
        assert(ab::get("modern_tank_chassis_9") && ab::get("modern_tank_artillery_chassis_9"));
        assert(!cross::registry->production.empty() && !cross::registry->inheritedIcons.empty());
    }
    auto* record=ab::get("modern_tank_chassis_1");
    assert(record);
    assert(record->view.title==!record->productionTitle.empty());
    if(std::filesystem::is_regular_file(home/"expected_titles.txt")){
        std::ifstream expectedTitles(home/"expected_titles.txt");
        std::string eq,key;
        int count=0;
        while(expectedTitles>>eq>>key){
            const auto* r=ab::get(eq);
            assert(r && r->productionTitle==(key=="-"?"":key) && r->view.title==(key!="-"));
            ++count;
        }
        assert(count>0);
        std::cout<<"Name3 verified "<<count<<std::endl;
    }
    for(const auto& [id,r]:ab::active->records){
        if(!r.hasStages)continue;
        if(workshop::platform(r.ordinary.family))assert(r.view.title==!r.productionTitle.empty());
        if(!r.productionTitle.empty())assert(r.view.title);
    }
    auto& g=record->group;
    auto check=[&](string_view expectedId,bool reverse){
        std::vector<Row> list(g.cards.size()+2);
        Rows rows{list.data(),int(list.size()),1,list.data()};
        for(size_t i=0;i<g.cards.size();++i){
            auto& c=g.cards[reverse?g.cards.size()-1-i:i];
            auto& row=list[rows.count++];
            row.text.second=txt(c.entity);
            row.priority=pickerPriority(ab::weight(c.entity));
        }
        selection::designer(g.id,rows,{},[](TextPair*){});
        auto* first=linking::defaultCard(&g,rows);
        if(expectedId=="none"){
            assert(!first && record->view.researchModel<0 && record->productionModel<0);
            return;
        }
        // Single-work exports can set the picker default without any stage overrides.
        constexpr string_view picker="picker-only:";
        if(expectedId.starts_with(picker)){
            assert(first && first->entity.find(expectedId.substr(picker.size()))!=string_view::npos);
            assert(record->view.researchModel<0 && record->productionModel<0);
            std::cout<<"picker default "<<first->entity<<" rows="<<rows.count-1<<std::endl;
            return;
        }
        assert(first && first->entity.find(expectedId)!=string_view::npos);
        assert(record->view.researchModel>=0 && record->productionModel>=0);
        assert(g.cards.at(record->view.researchModel).entity==first->entity);
        assert(g.cards.at(record->productionModel).entity==first->entity);
        assert(record->productionTexture==first->texture);
        std::cout<<"research production visible default "<<first->entity<<" rows="<<rows.count-1<<std::endl;
    };
    check(argv[3],true);
    check(argv[3],false);
    if(std::filesystem::is_regular_file(home/"tie")){
        assert(g.cards.size()==2 && g.cards[0].entity!=g.cards[1].entity);
        assert(!match::samePath(g.cards[0].texture,g.cards[1].texture));
        match::IconRow icons[3]{};
        icons[0].weight=match::special;
        match::IconRows gallery{icons,3,3};
        for(int i=0;i<2;++i){
            const auto& card=g.cards[i];
            assert(ab::weight(card.entity)==195099 && !card.texture.empty());
            auto& icon=icons[2-i];
            icon.weight=1950990;
            icon.icon.valid=1;icon.icon.kind=1;icon.icon.texture=&icon;
            icon.icon.text=txt(card.texture);
        }
        for(int i=0;i<2;++i){
            auto& card=g.cards[i];
            assert(linking::linked(&g,card.entity)==&card);
            assert(match::choose(gallery,icons,card.texture)==&icons[2-i].icon);
            assert(icontitle::keyForRow(&g,icons[2-i])==keyFor(card.entity));
        }
        std::cout<<"equal 1950.99 both model orders and both manual icon/title links PASS"<<std::endl;
    }
    divisionReplay(home/"rows.txt");
    for(auto& card:g.cards){
        Row items[3]{};
        Rows visible{items,3,3,items};
        items[1].text.second=txt("unknown_third_party_entity");
        items[2].text.second=txt(card.entity);
        selection::designer(g.id,visible,{},[](TextPair*){});
        assert(visible.count==3);
        if(ab::automatic(card.entity))assert(linking::defaultCard(&g,visible)==&card);
        else assert(!linking::defaultCard(&g,visible));
        assert(linking::linked(&g,card.entity) && !keyFor(card.entity).empty());
    }
    // Unknown models and manually saved duplicate aliases survive the union.
    for(auto& saved:g.cards){
        std::vector<Row> data(g.cards.size()+1);
        Rows list{data.data(),int(data.size()),1,&data};
        for(auto& c:g.cards)data[list.count++].text.second=txt(c.entity);
        selection::designer(g.id,list,saved.entity,[](TextPair*){});
        assert(std::any_of(data.begin()+1,data.begin()+list.count,
            [&](auto& r){return r.text.second.view()==saved.entity;}));
    }
}
