#pragma once
#include <stdexcept>
#include <vector>
#include <cctype>
namespace hio4::workshop {
namespace fs=std::filesystem;
using std::string;
inline void require(bool ok,const char* why="invalid JSON"){
    if(!ok)throw std::runtime_error(why);
}
inline string read(const fs::path& p){
    require(fs::is_regular_file(p) && fs::file_size(p)<=4194304,"missing or oversized input");
    std::ifstream f(p,std::ios::binary);
    string s((std::istreambuf_iterator<char>(f)),{});
    require(!f.bad() && s.find('\0')==s.npos,"invalid input");
    if(s.starts_with("\xef\xbb\xbf"))s.erase(0,3);
    return s;
}
// Only the launcher and manifest schema are accepted: objects, arrays,
// strings, booleans, null and integral version fields. Reject duplicate keys.
struct Value{
    char kind{};
    string text;
    std::map<string,Value> fields;
    std::vector<Value> items;
    const Value& get(const string& key,char type)const{
        auto it=fields.find(key);
        require(it!=fields.end() && it->second.kind==type,"missing or mistyped field");
        return it->second;
    }
    const string& str(const string& key)const{return get(key,'"').text;}
};
struct Reader{
    string_view s;
    char peek()const{return s.empty()?0:s.front();}
    char take(){require(!s.empty());char c=peek();s.remove_prefix(1);return c;}
    void ws(){while(peek() && std::isspace((unsigned char)peek()))take();}
    int hex(){
        int n=0;
        for(int i=0;i<4;++i){
            int c=std::tolower((unsigned char)take());
            require(std::isxdigit(c));
            n=n*16+(c<='9'?c-'0':c-'a'+10);
        }
        return n;
    }
    string quoted(){
        require(take()=='"');
        string out;
        while(peek()!='"'){
            char c=take();
            require((unsigned char)c>=32);
            if(c!='\\'){out+=c;continue;}
            c=take();
            if(c!='u'){
                auto pos=string_view("\"\\/bfnrt").find(c);
                require(pos!=s.npos);
                out+="\"\\/\b\f\n\r\t"[pos];
                continue;
            }
            int n=hex();
            if(n>=0xd800 && n<=0xdbff){
                require(take()=='\\' && take()=='u');
                int low=hex();
                require(low>=0xdc00 && low<=0xdfff);
                n=65536+1024*(n-0xd800)+low-0xdc00;
            }
            require(n && (n<0xd800 || n>0xdfff));
            if(n<128){out+=char(n);continue;}
            if(n>=65536)out+=char(240|(n>>18));
            if(n>=2048)out+=char((n>=65536?128:224)|((n>>12)&63));
            out+=char((n>=2048?128:192)|((n>>6)&63));
            out+=char(128|(n&63));
        }
        take();
        return out;
    }
    Value parse(int depth=0){
        require(depth<16);
        ws();
        Value v;
        v.kind=peek();
        if(peek()=='"')v.text=quoted();
        else if(peek()=='{' || peek()=='['){
            bool obj=take()=='{';
            char end=obj?'}':']';
            ws();
            if(peek()!=end)for(;;){
                if(obj){
                    string key=quoted();ws();require(take()==':');
                    require(v.fields.emplace(key,parse(depth+1)).second);
                }else v.items.push_back(parse(depth+1));
                ws();
                if(peek()==end)break;
                require(take()==',');ws();
            }
            take();
        }else{
            if(std::isdigit((unsigned char)peek()))v.kind='#';
            while(std::isalnum((unsigned char)peek()))v.text+=take();
            require(v.text=="true" || v.text=="false" || v.text=="null" ||
                (!v.text.empty() && v.text.find_first_not_of("0123456789")==string::npos));
        }
        ws();
        if(!depth)require(s.empty() && v.kind=='{');
        return v;
    }
};
inline Value json(const fs::path& p){return Reader{read(p)}.parse();}
inline fs::path pathOf(string s){
    std::replace(s.begin(),s.end(),'\\','/');
    require(!s.starts_with("//") && s.find_first_of("\r\n")==string::npos,"invalid path");
    fs::path p(std::u8string(s.begin(),s.end()));
    for(auto& part:p)require(part!="..","parent path");
    return p;
}
// Respect explicit -userdir even when the chosen user's playset is empty.
inline fs::path userHome(const fs::path& docs,const fs::path& game,const std::vector<std::wstring>& args){
    for(size_t i=1;i<args.size();++i){
        const auto& a=args[i];
        if(a.starts_with(L"-userdir=") || a==L"-userdir"){
            auto value=a==L"-userdir"?args.at(i+1):a.substr(9);
            require(!value.empty(),"empty userdir");
            return game/fs::path(value);
        }
    }
    if(fs::is_regular_file(game/"userdir.txt")){
        auto content=read(game/"userdir.txt");
        auto start=content.find_first_not_of(" \t\"\r\n");
        if(start!=string::npos){
            auto value=content.substr(start,content.find_last_not_of(" \t\"\r\n")-start+1);
            return game/pathOf(value);
        }
    }
    return docs/"Paradox Interactive"/"Hearts of Iron IV";
}
struct Mod{string name;fs::path root;};
inline Mod descriptor(const fs::path& home,const string& ref,const fs::path& workshop){
    auto file=pathOf(ref);
    require(!file.has_root_path() && file.parent_path()=="mod" && file.extension()==".mod","invalid descriptor path");
    auto source=read(home/file);
    Reader r{source};
    Mod m;
    string remote;
    int depth=0;
    while(!r.s.empty()){
        r.ws();
        if(!r.peek())break;
        if(r.peek()=='#'){while(r.peek() && r.take()!='\n'){}continue;}
        if(r.peek()=='{'){++depth;r.take();continue;}
        if(r.peek()=='}'){require(--depth>=0,"descriptor braces");r.take();continue;}
        if(r.peek()=='"'){
            r.take();
            while(r.take()!='"'){}
            continue;
        }
        string key;
        while(std::isalnum((unsigned char)r.peek()) || r.peek()=='_')key+=r.take();
        if(key.empty()){r.take();continue;}
        if(depth || (key!="name" && key!="path" && key!="archive" && key!="remote_file_id"))continue;
        r.ws();require(r.take()=='=',"descriptor assignment");r.ws();
        string val;
        if(r.peek()=='"'){
            r.take();
            while(r.peek()!='"')val+=r.take();
            r.take();
        }else while(r.peek() && !std::isspace((unsigned char)r.peek()) && r.peek()!='#')val+=r.take();
        if(key=="name")m.name=val;
        else if(key=="remote_file_id")remote=val;
        else{
            auto p=pathOf(val);
            require(!p.empty() && (p.is_absolute() || !p.has_root_path()),"invalid mod path");
            m.root=p.is_absolute()?p:home/p;
        }
    }
    if(m.root.empty() && !workshop.empty() && !remote.empty() && remote.size()<=20 &&
        remote.find_first_not_of("0123456789")==string::npos)m.root=workshop/remote;
    require(!depth && !m.name.empty() && !m.root.empty() &&
            (fs::is_directory(m.root) || (m.root.extension()==".zip" && fs::is_regular_file(m.root))),"unresolved descriptor");
    return m;
}
}
