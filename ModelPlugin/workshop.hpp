#pragma once
#include "input.hpp"
namespace hio4::ab {
inline bool automatic(string_view alias){
    return !active || !active->supplement.contains(alias);
}
inline std::pair<size_t,int> rank(string_view alias){
    if(!active || !automatic(alias))return {};
    auto it=active->origins.find(alias);
    return {it==active->origins.end()?0:it->second.second+1,weight(alias)};
}
}
namespace hio4::workshop {
    constexpr bool platform(string_view family){
    return family.find("chassis")!=family.npos || family.find("airframe")!=family.npos ||
           family.find("ship_hull")!=family.npos;
}
struct Pack {
    std::map<string,string> titles;
    string id;
    bool defaults=true;
    cross::Registry registry;
    std::map<string,string,std::less<>> models;
    void load(Source& dir,const std::set<string>& enabled){
        auto m=Reader{dir.load("manifest.json")}.parse();
        require(m.str("type")=="HIO4ModelPlugin" && m.get("schema_version",'#').text=="1","unsupported schema");
        require(m.get("requires_plugin",'f').text=="false" && m.get("native_fallback",'t').text=="true","native fallback required");
        auto version=m.str("minimum_plugin_version");
        std::array<unsigned,3> parts{};
        const auto end=version.data()+version.size();
        const char* pos=version.data();
        for(int i=0;i<3;i++){
            auto [p,err]=std::from_chars(pos,end,parts[i]);
            require(err==std::errc{} && (i==2?p==end:p!=end && *p=='.'),"invalid version");
            pos=i==2?p:p+1;
        }
        require(parts<=std::array<unsigned,3>{0,9,27},"newer plugin required");
        id=m.str("id");
        require(id.size()==19 && id.starts_with("h4_") && ab::Profile::ident(id) && !m.str("name").empty(),"invalid identity");
        for(auto& dep:m.get("dependencies",'[').items)
            require(dep.kind=='"' && enabled.contains(dep.text),"missing enabled dependency");
        for(auto& [key,v]:m.get("models",'{').fields){
            require(v.kind=='"' && ab::Profile::ident(v.text) && v.text.ends_with("_entity"),"invalid model");
            models.emplace(key,v.text);
        }
        require(m.str("protocol")=="B2F1" && m.str("stamp").starts_with("H4X_F_"),"unsupported export protocol");
        auto flag=m.fields.find("provide_defaults");
        require(flag!=m.fields.end() && (flag->second.kind=='t' || flag->second.kind=='f'),"invalid default switch");
        defaults=flag->second.kind=='t';
    
        if(auto it=m.fields.find("production_titles");it!=m.fields.end()){
            require(it->second.kind=='{',"invalid production titles");
            for(auto& [scope,v]:it->second.fields){
                auto sep=scope.find('/');
                require((sep==3 || scope.starts_with("*/")) &&
                        (sep==1 || ab::Profile::ident(scope.substr(0,sep))) &&
                        ab::Profile::ident(scope.substr(sep+1)) && v.kind=='"' &&
                        (v.text.empty() || ab::Profile::ident(v.text)), "invalid production title key");
                titles.emplace(scope,v.text);
            }
        }
        require(registry.load(dir,m.str("stamp")) && registry.selection.enabled,"invalid owners or selection");
        for(auto& [key,p]:registry.profiles)
            for(auto& [alias,w]:p.weights)
                require(models.contains(alias) && alias.starts_with("H4M_H4X_"+id.substr(3)+"_"),"unknown alias");
    }
};
struct Candidate{
    const ab::Profile* source;
    const ab::Record* record;
    size_t index;
    size_t order;
    const auto& card()const{return record->ordinary.cards[index];}
};
using Packs=std::vector<std::unique_ptr<Pack>>;
// Resolve each pack's country projection before combining. The B compiler
// has already expanded inherited rows for explicitly registered countries.
inline void project(cross::Registry& dest,const Packs& packs,const string& tag){
    std::map<string_view,std::vector<Candidate>> rows;
    upgrade::Rules::Patch defaults{};
    for(size_t i=0;i<packs.size();++i){
        auto& r=packs[i]->registry;
        auto it=r.byTag.find(tag);
        auto p=it==r.byTag.end()?r.fallback:it->second;
        if(!p)continue;
        if(!p->records.empty())defaults=p->buttons.defaults;
        for(auto& [eq,rec]:p->records){
            for(size_t j=0;j<rec.ordinary.cards.size();++j){
                rows[eq].push_back({p,&rec,j,i});
            }
        }
    }
    auto& out=dest.profiles[tag];
    if(rows.empty())return;
    out.policy.mode=stock::Mode::imported;
    out.policy.source=4;
    out.buttons.valid=!rows.empty();
    out.buttons.defaults=defaults;
    for(auto& [eq,list]:rows){
        std::stable_sort(list.begin(),list.end(),[](auto a,auto b){
            if(a.order!=b.order)return a.order>b.order;
            return a.card().hundredths>b.card().hundredths;
        });
        auto last=std::find_if(list.begin(),list.end(),[&](const auto& c){return packs[c.order]->defaults;});
        if(last==list.end())last=list.begin();
        auto& src=*last->source;
        auto& base=*last->record;
        out.policies.emplace(out.intern(eq),src.policy);
        if(src.policy.icons)out.policy=src.policy;
        auto opts=src.buttons.forId(eq);
        out.buttons.equipment[string(eq)]={opts.variant?1:-1,opts.model?1:-1,opts.icon?1:-1};
        out.nameRules.emplace(out.intern(eq),&*out.strings.emplace(src.names).first);
        auto k=out.intern(eq);
        dest.equipment.insert(k);
        auto& rec=out.records[k];
        rec.group={k,-1,-1,{},-1,true,false};
        rec.view={k,0,-1,-1,1,false};
        rec.ordinary={k,out.intern(base.ordinary.family),{},false};
        rec.base=out.intern(base.base);
        // Stage indices are local to the source table, never indices in the merged list.
        const Candidate* stage=nullptr;
        for(auto& c:list)if(packs[c.order]->defaults && c.record->hasStages && (!stage || stage->order<c.order))stage=&c;
        if(stage){
            auto& from=*stage->record;
            rec.hasStages=true;
            rec.view.title=from.view.title && !platform(from.ordinary.family) && !platform(eq);
    
            // Resolve against the winning work only. An empty entry explicitly
            // requests the host's native production name. Legacy packs keep F2.
            const auto& titles=packs[stage->order]->titles;
            auto title=titles.find(tag+"/"+string(eq));
            if(title==titles.end())title=titles.find("*/"+string(eq));
            if(title!=titles.end()){
                rec.productionTitle=out.intern(title->second);
                rec.view.title=!rec.productionTitle.empty();
            }
            if(!from.productionTexture.empty())rec.productionTexture=out.intern(from.productionTexture);
        }
        for(auto c:list){
            auto& pair=c.record->group.cards[c.index];
            auto e=out.intern(pair.entity),t=out.intern(pair.texture);
            auto srcEntity=out.intern(packs[c.order]->models.at(string(pair.entity)));
            require(out.origins.emplace(e,std::make_pair(srcEntity,c.order)).second,"duplicate registered alias");
            if(stage && stage->record==c.record){
                int idx=int(c.index),merged=int(rec.group.cards.size());
                if(idx==c.record->view.researchModel)rec.view.researchModel=merged;
                if(idx==c.record->group.model)rec.group.model=merged;
                if(idx==c.record->productionModel)rec.productionModel=merged;
            }
            rec.group.cards.push_back({e,t,pair.linked<0?-1:int(rec.ordinary.cards.size())});
            rec.ordinary.cards.push_back({e.data(),c.card().hundredths,t.data()});
            out.weights.emplace(e,c.card().hundredths);
            if(!packs[c.order]->defaults)out.supplement.insert(e);
            if(!t.empty())out.icons.emplace(t,c.source->iconWeights.at(pair.entity));
        }
    }
    if(tag=="*")dest.fallback=&out;
    else dest.byTag.emplace(tag,&out);
}
// Retain each source policy separately. An all-equipment filter must not
// broaden an unrelated imported-only filter. Allows are always unioned.
inline void combine(cross::Registry& out,Packs& packs){
    auto& dst=out.selection;
    for(auto& pack:packs){
        auto& r=pack->registry;
        for(auto& [tag,pictures]:r.production)
            for(auto& [eq,images]:pictures){
                auto& into=out.production[tag][eq];
                into.insert(into.end(),images.begin(),images.end());
            }
        out.inheritedIcons.insert(r.inheritedIcons.begin(),r.inheritedIcons.end());
        auto& src=r.selection;
        // A shared physical parent is one choice per precise equipment.
        for(auto& [tag,eqs]:src.allow)
            for(auto& [eq,names]:eqs)
                for(auto& [name,token]:names)
                    if(auto m=pack->models.find(name);m!=pack->models.end())
                    {
                        dst.parents.emplace(name,m->second);
                        dst.priority.emplace(name,pack->defaults?dst.sources.size()+1:0);
                    }
        dst.all|=src.all;
        dst.enabled=true;
        for(auto& [tag,eqs]:src.allow)
            for(auto& [eq,names]:eqs)
                for(auto& [name,token]:names){
                    auto& target=dst.allow[tag][eq][name];
                    if(target.empty())target=token;
                    else if(target!=token)target="-";
                }
        dst.sources.push_back(std::move(src));
    }
}
template<class Log>
std::unique_ptr<cross::Registry> discover(const fs::path& home,Log log,const fs::path& workshop={}){
    auto launcher=json(home/"dlc_load.json");
    std::vector<Mod> mods;
    std::set<string> enabled;
    for(auto& item:launcher.get("enabled_mods",'[').items){
        try{
            require(item.kind=='"',"invalid enabled entry");
            auto m=descriptor(home,item.text,workshop);
            enabled.insert(m.name);
            mods.push_back(std::move(m));
        }catch(const std::exception& e){log("descriptor: "+string(e.what()));}
    }
    Packs packs;
    for(auto& m:mods){
        try{
            Source dir(m.root);
            if(!dir.has("manifest.json"))continue;
            auto p=std::make_unique<Pack>();
            p->load(dir,enabled);
            for(auto& prev:packs)if(prev->id!=p->id)
                for(auto& [key,value]:p->models)require(!prev->models.contains(key),"alias collision");
            std::erase_if(packs,[&](auto& old){return old->id==p->id;});
            log("accepted "+p->id);
            packs.push_back(std::move(p));
        }catch(const std::exception& e){log(m.name+": "+e.what());}
    }
    log("enabled directories/archives="+std::to_string(mods.size())+" active works="+std::to_string(packs.size()));
    if(packs.empty())return {};
    auto out=std::make_unique<cross::Registry>();
    std::set<string> tags{"*"};
    for(auto& p:packs){
        for(auto& [tag,profile]:p->registry.byTag)tags.insert(tag);

    }
    for(auto& tag:tags)project(*out,packs,tag);
    for(auto& p:packs)if(!p->registry.profiles.empty())out->inactive.buttons=p->registry.inactive.buttons;
    combine(*out,packs);
    return out;
}
}
