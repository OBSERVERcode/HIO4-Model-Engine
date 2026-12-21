// This table does not grant visibility. Only match a native alias that has
// survived the game's own DLC, recipient and role conditions and is first.
std::map<std::string,std::string,std::less<>> inheritedIcons;
bool loadInherited(workshop::Source& dir){
    auto file="inherited_icons.tsv";
    if(!dir.has(file))return true;
    std::istringstream input(dir.load(file));
    std::string line;
    while(std::getline(input,line)){
        if(line.size()>512 || inheritedIcons.size()>=65536)return false;
        std::istringstream fields(line);
        std::string key,tex,extra;
        if(!(fields>>key>>tex) || fields>>extra || !key.starts_with("H4F_") ||
           !key.ends_with("_entity") || !ab::Profile::ident(key) ||
           !byTag.contains(key.substr(4,3)) || !tex.starts_with("gfx/") ||
           !tex.ends_with(".dds") || tex.size()>240 || tex.find("..")!=tex.npos ||
           tex.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_/.-")!=tex.npos ||
           !inheritedIcons.emplace(key,tex).second)return false;
    }
    return input.eof() && !input.bad();
}
string_view inheritedTexture(string_view id,const upgrade::Rows& rows)const{
    if(!upgrade::sane(rows) || rows.count!=2)return {};
    const auto key=rows.data[1].text.second.view();
    if(!stock::inherited(id,key))return {};
    auto it=inheritedIcons.find(key);
    return it==inheritedIcons.end()?string_view{}:string_view(it->second);
}
