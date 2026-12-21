#pragma once
#include "upgrade.hpp"
#include <map>
#include <string>
#include <array>
#include <sstream>
namespace upgrade {
// The ordinary window can reset a production icon even with no imported
// card. Keep these contexts separate from both the registry and filtering.
inline const Set *windowPack(string_view id){
    if(id.empty() || id.size()>240)return nullptr;
    if(auto *p=lookup(id))return p;
    using Native=std::map<std::string,Set,std::less<>>;
    static thread_local Native native[2];
    auto &registry=native[soviet?1:0];
    auto found=registry.find(id);
    if(found!=registry.end())return &found->second;
    if(registry.size()>=4096)return nullptr;
    auto it=registry.try_emplace(std::string(id)).first;
    it->second={it->first,{}, {},soviet};
    return &it->second;
}
struct Options { bool variant=true,model=true,icon=false; };
struct Rules {
    using Patch=std::array<int,3>;
    using Map=std::map<std::string,Patch,std::less<>>;
    Map families,equipment;
    Patch defaults{};
    bool valid=false;
    static string_view trim(string_view s){
        auto i=s.find_first_not_of(" \t\r\n");
        return i==s.npos ? string_view{} : s.substr(i,s.find_last_not_of(" \t\r\n")-i+1);
    }
    static string_view familyOf(string_view id){
        auto n=id.rfind('_');
        if(n==id.npos || n+1==id.size() || id.find_first_not_of("0123456789",n+1)!=id.npos)return id;
        return id.substr(0,n);
    }
    Options forId(string_view id) const {
        if(!valid || id.empty())return {false,false,false};
        Options out;
        auto apply=[&](const Patch &p){
            if(p[0])out.variant=p[0]>0;
            if(p[1])out.model=p[1]>0;
            if(p[2])out.icon=p[2]>0;
        };
        apply(defaults);
        if(auto it=families.find(familyOf(id));it!=families.end())apply(it->second);
        if(auto it=equipment.find(id);it!=equipment.end())apply(it->second);
        if(!out.variant)out.icon=out.model=false;
        return out;
    }
    Options get(const Set *p)const {return forId(p?p->equipment:string_view{});}
    bool load(std::istream &input){
        Rules tmp;
        Patch *cur=nullptr;
        std::string raw;
        bool assigned=false;
        while(std::getline(input,raw)){
            if(raw.size()>4096)return false;
            auto s=string_view(raw);
            if(s.starts_with("\xef\xbb\xbf"))s.remove_prefix(3);
            s=trim(s.substr(0,s.find_first_of("#;")));
            if(s.empty())continue;
            if(s.starts_with("[") && s.ends_with("]")){
                auto section=trim(s.substr(1,s.size()-2));
                if(section=="default"){cur=&tmp.defaults;continue;}
                bool family=section.starts_with("family.");
                if(!family && !section.starts_with("equipment."))return false;
                section.remove_prefix(family?7:10);
                if(section.empty() || section.size()>220 ||
                   section.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")!=section.npos)return false;
                cur=&(family?tmp.families:tmp.equipment)[std::string(section)];
                continue;
            }
            auto eq=s.find('=');
            if(eq==s.npos || !cur)return false;
            auto field=trim(s.substr(0,eq)),v=trim(s.substr(eq+1));
            int idx=field=="variant"?0:field=="model"?1:field=="icon"?2:-1;
            if(idx<0 || (v!="on" && v!="off") || (*cur)[idx])return false;
            (*cur)[idx]=v=="on"?1:-1;
            assigned=true;
        }
        if(!assigned || input.bad())return false;
        tmp.valid=true;
        *this=std::move(tmp);return true;
    }
};
}

