// This table is scoped to an exported Mod. Never guess aliases from model
// names or asset prefixes. A B-2f marker requires its own complete table.
struct Selection {
    
    bool scoped=false;
    std::set<std::string,std::less<>> equipment;
    bool permits(string_view id)const{
        return !scoped || equipment.contains(id);
    }
    bool enabled=false,all=false;
    std::vector<Selection> sources;
    std::map<std::string,std::string,std::less<>> parents;
    std::map<std::string,size_t,std::less<>> priority;
    using Names=std::map<std::string,std::string,std::less<>>;
    using Equipment=std::map<std::string,Names,std::less<>>;
    std::map<std::string,Equipment,std::less<>> allow;
    std::set<std::string,std::less<>> hidden;
    const std::string* lookup(string_view tag,string_view eq,string_view name)const{
        auto c=allow.find(tag);
        if(c==allow.end())return nullptr;
        auto e=c->second.find(eq);
        if(e==c->second.end())return nullptr;
        auto n=e->second.find(name);
        return n==e->second.end()?nullptr:&n->second;
    }
    const std::string* find(string_view tag,string_view eq,string_view name)const{
        if(auto entry=lookup(tag,eq,name))return entry;
        return lookup("*",eq,name);
    }
    bool load(workshop::Source& dir,string_view stamp){
        if(!stamp.starts_with("H4X_F_"))return true;
        scoped=dir.has("selection_scoped.tsv");
        std::istringstream input(dir.load(scoped?"selection_scoped.tsv":"selection.tsv"));
        std::string line,magic,key,scope,h,o,extra;
        int expected=0;
        if(!std::getline(input,line) || line.size()>256)return false;
        std::istringstream header(line);
        if(!(header>>magic>>key>>scope>>h>>o>>expected) || header>>extra ||
           magic!=(scoped?"F5E1":"B2F1") || key!=stamp || (scope!="all" && scope!="imported") ||
           (h!="0" && h!="1") || (o!="0" && o!="1") || expected<1 || expected>100000)return false;
        all=scope=="all";
        while(std::getline(input,line)){
            if(--expected<0 || line.size()>1024 || line.find('\0')!=line.npos)return false;
            std::istringstream in(line);
            std::string op,tag,eq,name,group;
            if(!(in>>op))return false;
            if(scoped && op=="E"){
                if(!(in>>eq) || in>>extra || !ab::Profile::ident(eq) || !equipment.emplace(eq).second)return false;
            }else if(op=="K"){
                if(!(in>>tag>>eq>>name>>group) || in>>extra || name.size()>512 ||
                   !ab::Profile::ident(eq) || (tag!="*" && (tag.size()!=3 ||
                     tag.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")!=tag.npos)) ||
                   (group!="-" && (group.size()!=24 || group.find_first_not_of("0123456789abcdef")!=group.npos)) ||
                   !allow[tag][eq].emplace(name,group).second)return false;
            }else if((op=="H" && h=="1") || (op=="O" && o=="1")){
                if(!(in>>name) || in>>extra || name.size()>512 || !hidden.emplace(name).second)return false;
            }else return false;
        }
        enabled=input.eof() && !input.bad() && expected==0 && !allow.empty();
        return enabled;
    }
};
