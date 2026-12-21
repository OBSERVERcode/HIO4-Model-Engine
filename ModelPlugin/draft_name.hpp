#pragma once
#include <string>
#include <string_view>
#include <istream>
#include <optional>
namespace hio4::draftname {
using std::string_view;
inline string_view trim(string_view value) {
    auto first=value.find_first_not_of(" \t\r\n");
    if(first==value.npos)return {};
    return value.substr(first,value.find_last_not_of(" \t\r\n")-first+1);
}
// No changes for malformed values or two competing rules for the same chassis.
inline std::optional<bool> setting(std::istream &input,string_view id,bool compiled) {
    std::string line;
    bool seen=false,result=compiled;
    while(std::getline(input,line)){
        string_view s=line;
        if(s.starts_with("\xef\xbb\xbf"))s.remove_prefix(3);
        s=trim(s.substr(0,s.find_first_of("#;")));
        const auto sep=s.find('=');
        if(s.empty() || trim(s.substr(0,sep))!=id)continue;
        if(seen || sep==s.npos)return std::nullopt;
        seen=true;
        const auto value=trim(s.substr(sep+1));
        if(value=="on")result=true;
        else if(value=="off")result=false;
        else if(value!="auto")return std::nullopt;
    }
    if(input.bad() || (input.fail() && !input.eof()))return std::nullopt;
    return result;
}
inline bool enabled(std::istream &input,string_view id,bool compiled) {
    return setting(input,id,compiled).value_or(false);
}
inline bool valid(string_view name,string_view key){
    return !trim(name).empty() && name.find(key)==name.npos &&
           name.find_first_of("$\r\n")==name.npos && name.find('\0')==name.npos;
}
}
