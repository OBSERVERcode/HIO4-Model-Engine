#pragma once
#include <set>
#include <map>
#include <charconv>
#include <filesystem>
#include <fstream>
#include <memory>
#include "rules.hpp"
#include "model_filter.hpp"
    #include "source.hpp"
// Data owned by the loaded test profile for the lifetime of all open designers.
namespace hio4::ab {
struct Record {
    string_view productionTitle{};
    bool hasStages=false;
    linking::Group group;
    linking::View view;
    upgrade::Set ordinary;
    string_view base;
    string_view productionTexture{};
    int productionModel=-1;
};
struct Profile {
    
    std::map<string_view,std::pair<string_view,size_t>> origins;
    std::set<string_view> supplement;
    std::map<string_view,stock::Policy> policies;
    std::map<string_view,int64_t> iconWeights;
    std::map<string_view,const std::string*> nameRules;
    const std::string& namesFor(string_view id)const{
        auto it=nameRules.find(id);
        return it==nameRules.end()?names:*it->second;
    }
    std::set<std::string,std::less<>> strings;
    std::map<string_view,Record> records;
    std::map<string_view,int> weights;
    std::set<std::pair<string_view,int64_t>> icons;
    upgrade::Rules buttons;
    stock::Policy policy;
    std::string names;
    string_view intern(string_view s){return *strings.emplace(s).first;}
    static bool ident(string_view v){
        return !v.empty() && v.size()<=180 &&
          v.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")==v.npos;
    }
    bool load(workshop::Source& dir,bool manager=false,const std::string& crossFile={}){
        std::istringstream file(dir.load(crossFile)),cfg(dir.load("buttons.ini")),
            filter(dir.load("model_filter.ini")),n(dir.load("designer_names.ini"));
        if(!file || !cfg || !filter || !n || !buttons.load(cfg) || !stock::parse(filter,policy))return false;
        std::string line;
        while(std::getline(n,line)){if(names.size()+line.size()>262144)return false;names+=line+'\n';}
        if(names.empty() || n.bad())return false;
        while(std::getline(file,line)){
            if(line.size()>1024)return false;
            std::istringstream in(line);
            std::string id,family,base,entity,texture,extra;
            int w;
            if(!(in>>id>>family>>base>>entity>>texture>>w))return false;
            int iw=w,link=1;
            in>>std::ws;
            if(!in.eof() && (!manager || !(in>>iw>>link) || in>>extra ||
                             iw<100000 || iw>299999 || (link!=0 && link!=1)))return false;
            const bool modelOnly=manager && !crossFile.empty() && texture=="-" && !link;
            if(!ident(id)||!ident(family)||!ident(base)||!ident(entity)||!(crossFile.empty()?entity.starts_with((manager?"H4M_H4MM_USA_":"H4M_H4AB_USA_")+id+"_"):
                 (entity.starts_with("H4M_H4X_") && entity.ends_with("_"+id+"_entity")))
               || !entity.ends_with("_entity") || w<100000 || w>299999 || texture.size()>240 ||
               (!modelOnly && (!texture.starts_with("gfx/") || !texture.ends_with(".dds") || texture.find("..")!=texture.npos ||
               texture.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_/.-")!=texture.npos)))return false;
            if(modelOnly)texture.clear();
            const auto k=intern(id),e=intern(entity),t=intern(texture);
            auto &r=records[k];
            auto &cards=r.ordinary.cards;
            if(cards.empty()){
                r.group={k,crossFile.empty()?0:-1,crossFile.empty()?0:-1,{},-1,true,false};
                r.view={k,0,-1,-1,1,false};
                r.ordinary={k,intern(family),{},false};
                r.base=intern(base);
            }
            if(r.base!=base || r.ordinary.family!=family ||
               (!cards.empty() && cards.back().hundredths<=w) || !weights.emplace(e,w).second)return false;
            if(crossFile.empty())for(auto &c:cards)if(match::samePath(c.texture,t))return false;
            r.group.cards.push_back({e,t,link?int(cards.size()):-1});
            cards.push_back({e.data(),w,t.data()});
            if(!t.empty())icons.emplace(t,int64_t(iw)*10);
    iconWeights.emplace(e,int64_t(iw)*10);
        }
        if(file.bad() || records.empty())return false;
        // Optional, separate from picker order. Missing file keeps the old B profile.
        if(manager && dir.has((crossFile.empty()?"stages.tsv":"stages_"+crossFile))){
            std::istringstream input(dir.load(crossFile.empty()?"stages.tsv":"stages_"+crossFile));
            if(!input)return false;
            std::set<std::string> seen;
            while(std::getline(input,line)){
                if(line.size()>640)return false;
                std::istringstream ss(line);
                std::string id,texture,extra;
                int research,production,initial,title;
                if(!(ss>>id>>research>>production>>initial>>title>>texture) || ss>>extra ||
                   !seen.insert(id).second || !records.contains(id) || (title!=0 && title!=1))return false;
                auto &r=records.at(id);
                if(r.base!=id)return false;
                for(int index:{research,production,initial})
                    if(index < -1 || index>=int(r.group.cards.size()))return false;
                if(texture!="-"){
                    if(texture.size()>240 || !texture.starts_with("gfx/") || !texture.ends_with(".dds") ||
                       texture.find("..")!=texture.npos ||
                       texture.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_/.-")!=texture.npos)return false;
                    r.productionTexture=intern(texture);
                }
                r.view.researchModel=research;
    r.hasStages=true;
                r.view.title=title;
                r.productionModel=production;
                if(initial>=0)r.group.model=initial;
            }
            if(!input.eof() || seen.empty())return false;
        }

        for(auto &[k,r]:records)if(r.group.cards.empty() || r.group.cards.size()!=r.ordinary.cards.size() || (!manager && !records.contains(r.base)))return false;
        return true;
    }
};
inline thread_local const Profile *active=nullptr;
inline const Record *get(string_view id){
    if(!active || soviet)return nullptr;
    auto it=active->records.find(id);
    return it==active->records.end()?nullptr:&it->second;
}
inline const upgrade::Set *ordinary(string_view id){auto r=get(id);return r?&r->ordinary:nullptr;}
inline const linking::Group *group(string_view id){auto r=get(id);return r?&r->group:nullptr;}
inline const linking::View *view(string_view id){auto r=get(id);return r?&r->view:nullptr;}
inline string_view target(string_view id){auto r=get(id);return r?r->group.cards.front().texture:string_view{};}
inline string_view baseOf(string_view id){auto r=get(id);return r?r->base:id;}
inline int weight(string_view e){
    if(!active)return 0;
    auto it=active->weights.find(e);
    return it==active->weights.end()?0:it->second;
}
inline bool signature(string_view path,int64_t w){
    for(int d=-1;d<=1;++d)if(active->icons.contains({path,w+d}))return true;
    return false;
}
}

#include "cross.hpp"
    #include "workshop.hpp"
