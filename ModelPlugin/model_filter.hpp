#pragma once
#include "linking.hpp"
#include "stock_routes.hpp"
#include "draft_name.hpp"
#include <vector>
#include <string>
#include <algorithm>
namespace hio4::stock {
    // The engine decides the condition first. Only a visible B-2 alias for this
// recipient and equipment can enable the model filter, even if the host also
// supplies an identical mesh. No name, icon or role link is inferred.
inline bool inherited(string_view id,string_view name){
    if(!crossCountry || !name.starts_with("H4F_"))return false;
    name.remove_prefix(4);
    if(name.size()!=3+1+id.size()+1+16+7 || name.substr(0,3)!=crossCountry || name[3]!='_')return false;
    name.remove_prefix(4);
    if(!name.starts_with(id) || name[id.size()]!='_' || !name.ends_with("_entity"))return false;
    return name.substr(id.size()+1,16).find_first_not_of("0123456789abcdef")==name.npos;
}
inline bool hasInherited(string_view id,const upgrade::Rows& rows){
    if(!upgrade::sane(rows))return false;
    for(int i=1;i<rows.count;++i)
        if(inherited(id,rows.data[i].text.second.view()))return true;
    return false;
}

using draftname::trim;
struct Entry {string_view id; unsigned source;};
inline constexpr Entry catalog[]={
#include "stock_models.inc"
};
inline unsigned official(string_view id){
    if(id.empty() || id.starts_with("H4M_"))return 0;
    auto it=std::lower_bound(std::begin(catalog),std::end(catalog),id,
        [](const Entry &a,string_view b){return a.id<b;});
    return it!=std::end(catalog) && it->id==id ? it->source:0;
}
enum class Mode{off,all,imported,blacklist,whitelist};
inline constexpr unsigned patchOrStock=5;
    
inline bool allowedStock(string_view id,string_view name){
    return official(name) && routes::allowed(id,name,soviet);
}
struct Policy {
    Mode mode{Mode::off};
    unsigned source{3};
    bool icons{true};
    std::vector<std::string> ids;
    bool divisionFollow=true;
    bool applies(string_view id,bool hasImport)const{
        if(id.empty())return false;
        switch(mode){
        case Mode::off:return false;
        case Mode::all:return true;
        case Mode::imported:return hasImport;
        case Mode::blacklist:return std::find(ids.begin(),ids.end(),id)!=ids.end();
        case Mode::whitelist:return std::find(ids.begin(),ids.end(),id)==ids.end();
        }
        return false;
    }
    const char *label()const{
        switch(mode){
        case Mode::all:return "all";
        case Mode::imported:return "imported";
        case Mode::blacklist:return "blacklist";
        case Mode::whitelist:return "whitelist";
        default:return "off";
        }
    }
};
inline bool parse(std::istream &input,Policy &output){
    output={};
    Policy tmp;
    bool mode=false,source=false,list=false,icons=false,division=false;
    std::string raw;
    while(std::getline(input,raw)){
        if(raw.size()>32768)return false;
        string_view s=raw;
        if(s.starts_with("\xef\xbb\xbf"))s.remove_prefix(3);
        s=trim(s.substr(0,s.find_first_of("#;")));
        if(s.empty())continue;
        auto at=s.find('=');
        if(at==s.npos)return false;
        auto k=trim(s.substr(0,at)),v=trim(s.substr(at+1));
        if(k=="mode" && !mode){
            mode=true;
            if(v=="off")tmp.mode=Mode::off;
            else if(v=="all")tmp.mode=Mode::all;
            else if(v=="imported")tmp.mode=Mode::imported;
            else if(v=="blacklist")tmp.mode=Mode::blacklist;
            else if(v=="whitelist")tmp.mode=Mode::whitelist;
            else return false;
        }else if(k=="division" && !division){
            division=true;
            if(v=="off")tmp.divisionFollow=false;
            else if(v!="follow")return false;
        }else if(k=="icons" && !icons){
            icons=true;
            if(v=="keep")tmp.icons=false;
            else if(v!="follow")return false;
        }else if(k=="source" && !source){
            source=true;
            if(v=="base")tmp.source=1;
            else if(v=="dlc")tmp.source=2;
            else if(v=="managed")tmp.source=4;
            else if(v=="patch_or_stock")tmp.source=patchOrStock;
            else if(v!="both")return false;
        }else if(k=="equipment" && !list){
            list=true;
            while(!v.empty()){
                const auto comma=v.find(',');
                auto id=trim(v.substr(0,comma));
                if(id.empty() || tmp.ids.size()>=1024)return false;
                tmp.ids.emplace_back(id);
                if(comma==v.npos)break;
                v=trim(v.substr(comma+1));
                if(v.empty())return false;
            }
        }else return false;
    }
    if(!mode || input.bad())return false;
    if(tmp.mode==Mode::blacklist || tmp.mode==Mode::whitelist){
        if(tmp.ids.empty())return false;
        for(auto &id:tmp.ids)if(std::none_of(std::begin(linking::groups),std::end(linking::groups),[&](auto &g){return g.id==id;}))return false;
    }
    output=std::move(tmp);return true;
}
struct Report {int before{},imported{},removed{},other{};bool applied{};};
inline bool member(const linking::Group *g,string_view name){
    return g && std::any_of(g->cards.begin(),g->cards.end(),[&](auto &c){return c.entity==name;});
}
#include "pool.inc"
struct CardWeight {string_view entity; int64_t display;};
inline constexpr CardWeight roleWeights[]={
#include "role_weights.inc"
};
// Leave the native model database and default row untouched. Only normalize
// the temporary rows the designer shows to the player.
inline int64_t displayWeights(upgrade::Rows &r,int64_t *shown=nullptr){
    int64_t before=0;
    if(!upgrade::sane(r))return 0;
    for(int i=1;i<r.count;++i){
        auto &row=r.data[i];
        const auto id=row.text.second.view();
    if(ab::active){
            if(int w=ab::weight(id)){
                before=row.priority;row.priority=upgrade::pickerPriority(w);
                if(shown)*shown=row.priority;
            }
            continue;
        }
        if(!id.starts_with("H4M_D2_"))continue;
        auto found=std::lower_bound(std::begin(roleWeights),std::end(roleWeights),id,
            [](auto &v,string_view key){return v.entity<key;});
        if(found==std::end(roleWeights) || found->entity!=id)continue;
        before=row.priority;
        row.priority=found->display;
        if(shown)*shown=row.priority;
    }
    return before;
}
inline Report filter(const Policy& p,string_view id,upgrade::Rows &r,Release release){
    Report result{};
    if(!upgrade::sane(r) || !release || id.empty())return result;
    result.before=r.count-1;
    auto g=linking::findGroup(id);
    // The first row is the built-in "default" control. Keep it even in all mode.
    for(int i=1;i<r.count;i++){
        const auto &text=r.data[i].text.second;
        auto name=text.view();
        if(name.empty() && text.length)return result;
        if(member(g,name) || inherited(id,name))++result.imported;
        else if(!official(name))++result.other;
    }
    result.applied=(p.source!=4 || result.imported>0) && p.applies(id,result.imported>0);
    if(!result.applied)return result;
    int dst=1;
    for(int i=1;i<r.count;i++){
        auto name=r.data[i].text.second.view();
    if(crossCountry && p.source==4 &&
               std::any_of(r.data+1,r.data+dst,[&](const auto& prior){return prior.text.second.view()==name;}))continue;
        if(p.source==patchOrStock){
            if(result.imported>0 ? !member(g,name) : !allowedStock(id,name))continue;
    if(ab::active && result.imported>0 &&
               std::any_of(r.data+1,r.data+dst,[&](const auto &prior){return prior.text.second.view()==name;}))continue;
        }else if(p.source==4 ? !member(g,name) && !inherited(id,name) : (official(name)&p.source)!=0)continue;
        if(i!=dst)std::swap(r.data[i],r.data[dst]);
        ++dst;
    }
    // Move whole rows (two native strings + weight), then release the tail exactly once.
    result.removed=r.count-dst;
    while(r.count>dst)release(&r.data[--r.count].text);
    
    if(ab::active && g && result.imported>0 && r.count>2){
        std::sort(r.data+1,r.data+r.count,[](const auto& a,const auto& b){
            return ab::weight(a.text.second.view())>ab::weight(b.text.second.view());
        });
    }
    return result;
}
}
