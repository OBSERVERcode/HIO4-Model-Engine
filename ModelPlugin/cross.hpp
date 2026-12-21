#pragma once
// Included after ab.hpp. Profiles and card pointers stay valid for the UI thread.
namespace hio4::cross {
#include "selection_rules.inc"
struct Registry {
    Selection selection;
    #include "native.inc"
    // Host production pictures are permitted only for a registered recipient
// and equipment. These entries never create a model, a default or a link.
using Pictures = std::map<std::string,std::vector<std::string>,std::less<>>;
std::map<std::string,Pictures,std::less<>> production;
bool loadProduction(workshop::Source& dir){
    const auto path="production_icons.tsv";
    if(!dir.has(path))return true;
    std::istringstream in(dir.load(path));
    std::string line;
    size_t count=0;
    while(std::getline(in,line)){
        if(line.size()>512 || ++count>65536)return false;
        std::istringstream fields(line);
        std::string tag,id,texture,extra;
        if(!(fields>>tag>>id>>texture) || fields>>extra)return false;
        auto owner=byTag.find(tag);
        if(owner==byTag.end() || !owner->second->records.contains(id) ||
           !texture.starts_with("gfx/") || !texture.ends_with(".dds") || texture.size()>240 ||
           texture.find("..")!=texture.npos || texture.find("//")!=texture.npos ||
           texture.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_/.-")!=texture.npos)return false;
        production[tag][id].push_back(texture);
    }
    return in.eof() && !in.bad();
}
bool productionIcon(string_view tag,string_view id,string_view path)const{
    auto owner=production.find(tag);
    if(owner==production.end())return false;
    auto eq=owner->second.find(id);
    if(eq==owner->second.end())return false;
    for(auto& candidate:eq->second)if(match::samePath(path,candidate))return true;
    return false;
}

    ab::Profile inactive;
    std::set<string_view> equipment;
    std::map<std::string,ab::Profile> profiles;
    std::map<std::string,const ab::Profile*> byTag;
    std::map<int,decltype(byTag)::const_iterator> byOwner;
    const ab::Profile* fallback{};
    bool mapped{};
    bool load(workshop::Source& dir,string_view stamp){
        std::istringstream in(dir.load("owners.tsv"));
        std::string line;
        if(!std::getline(in,line) || stamp!=line || !stamp.starts_with("H4X_") ||
           !ab::Profile::ident(stamp))return false;
        while(std::getline(in,line)){
            std::istringstream ss(line);
            std::string tag,key,extra;
            if(!(ss>>tag>>key) || ss>>extra || key.size()>8 || key[0]!='p' ||
               key.size()<2 || key.find_first_not_of("0123456789",1)!=key.npos)return false;
            if(tag!="*" && (tag.size()!=3 || tag[0]<'A' || tag[0]>'Z' ||
               tag.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")!=tag.npos))return false;
            auto [it,added]=profiles.try_emplace(key);
            auto &p=it->second;
            if(added && (!p.load(dir,true,key+".tsv") || (p.policy.mode!=stock::Mode::imported && p.policy.mode!=stock::Mode::off)))return false;
            if(tag=="*"){
                if(fallback)return false;
                fallback=&p;
            }else if(!byTag.emplace(tag,&p).second)return false;
        }
        if(!in.eof() || profiles.empty() || !loadProduction(dir) || !loadInherited(dir) || !selection.load(dir,stamp))return false;
        inactive.buttons=profiles.begin()->second.buttons;
        for(const auto &entry:profiles)
            for(const auto &record:entry.second.records)equipment.insert(record.first);
        return true;
    }
    template<class Resolve>
    bool select(int owner,Resolve resolve){
        ab::active=&inactive;
        crossCountry="*";
        if(owner<=0)return false;
        if(!mapped){
            for(auto it=byTag.begin();it!=byTag.end();++it){
                int id=0;
                resolve(&id,it->first.c_str());
                if(id>0 && !byOwner.emplace(id,it).second)byOwner[id]=byTag.end();
            }
            mapped=true;
        }
        auto pos=byOwner.find(owner);
        if(pos!=byOwner.end() && pos->second==byTag.end())return false;
        const auto *next=pos==byOwner.end()?fallback:pos->second->second;
        if(!next)return false;
        crossCountry=pos==byOwner.end()?"*":pos->second->first.c_str();
        // The old boolean distinguishes two legacy tables. Cross profiles use
        // the B table layout; the actual recipient is selected by native ID.
        soviet=false;
        ab::active=next;
        return true;
    }
};
inline thread_local std::unique_ptr<Registry> registry;
}
