// Included inside the adapter's anonymous namespace. No borrowed UI data survives a call.
namespace trace {
using std::string;
using std::to_string;
static std::ofstream output;
static SRWLOCK lock=SRWLOCK_INIT;
static size_t bytes=0, limit=16*1024*1024;
static std::atomic<bool> active{false};
static std::atomic<unsigned> serial{0};
static unsigned sequence=0;
static thread_local unsigned design=0;
static thread_local std::vector<string> names;
static thread_local string previous;
static thread_local pickname::Expected hidden{};
static thread_local unsigned revision=0;

string quote(string_view s){
    if(s.size()>8192 || (!s.empty() && !MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,
        s.data(),int(s.size()),nullptr,0))) return "null";
    string r="\"";
    for(unsigned char c:s){
        if(c=='"' || c=='\\')r+='\\';
        if(c<32){
            const char *hex="0123456789abcdef";
            r+="\\u00";r+=hex[c>>4];r+=hex[c&15];
        }else r+=char(c);
    }
    return r+'"';
}
void emit(string fields) noexcept {
    if(!active)return;
    AcquireSRWLockExclusive(&lock);
    try{
        if(active){
            string line="{\"seq\":"+to_string(++sequence)+",\"ms\":"+to_string(GetTickCount64())+
                ",\"design\":"+to_string(design)+","+fields+"}\n";
            if(bytes+line.size()>limit){
                line="{\"event\":\"limit\"}\n";
                active=false;
            }
            output<<line<<std::flush;
            bytes+=line.size();
            if(!output)active=false;
        }
    }catch(...){active=false;}
    ReleaseSRWLockExclusive(&lock);
}
void start(const std::filesystem::path &dir) noexcept {
    try{
        auto ini=dir/"diagnostics.ini";
        auto flag=[&](const wchar_t *k){return GetPrivateProfileIntW(L"logging",k,1,ini.c_str());};
        if(!flag(L"enabled") || !flag(L"model") || !flag(L"designer"))return;
        limit=std::clamp(GetPrivateProfileIntW(L"logging",L"max_mb",16,ini.c_str()),1u,64u)*1024ull*1024;
        SYSTEMTIME t{};GetLocalTime(&t);
        char file[100]{};
        std::snprintf(file,sizeof file,"%04u%02u%02u-%02u%02u%02u-%03u-%lu.jsonl",t.wYear,t.wMonth,t.wDay,
            t.wHour,t.wMinute,t.wSecond,t.wMilliseconds,GetCurrentProcessId());
        std::filesystem::create_directories(dir/"designer");
        auto path=dir/"designer"/file;
        if(std::filesystem::exists(path))return;
        output.open(path,std::ios::binary);
        active=output.good();
        emit("\"event\":\"start\",\"schema\":2,\"adapter\":\"0.9.22\",\"render_verified\":false");
    }catch(...){active=false;}
}
void begin() noexcept {
    design=++serial;names.clear();previous.clear();hidden={};revision=0;
}
void action(string_view kind,string_view id,string_view model={},string_view icon={}) noexcept {
    if(!active)return;
    try{emit("\"event\":\"action\",\"stage\":"+quote(kind)+",\"id\":"+quote(id)+
             ",\"model\":"+quote(model)+",\"icon\":"+quote(icon));}catch(...){}
}
void verified(string_view status,string_view id,string_view key,string_view value) noexcept {
    if(!active)return;
    try{
        if(!value.empty() && std::find(names.begin(),names.end(),value)==names.end()){
            if(names.size()==64)names.erase(names.begin());
            names.emplace_back(value);
        }
        emit("\"event\":\"name\",\"stage\":"+quote(status)+",\"id\":"+quote(id)+
             ",\"key\":"+quote(key)+",\"verified\":"+quote(value));
    }catch(...){}
}
// Only disclose a generated name which has already been verified, or an equipment key.
// Unrecognized input stays in UI-thread memory and is compared locally.
void edit(string_view stage,string_view id,const pickname::EditText &v) noexcept {
    if(!active || !pickname::sane(v) || v.length>96)return;
    try{
        string label;
        pickname::Expected e{};
        string_view known;
        for(const auto &name:names){
            if(e.decode(name) && pickname::matches(v,e)){known=name;break;}
        }
        if(!v.length)label="empty";
        else if(!known.empty())label="generated";
        else if(e.decode(id) && pickname::matches(v,e))label="equipment-key";
        else {
            if(!pickname::matches(v,hidden)){
                pickname::Track t{};
                if(!t.capture(&v,v))return;
                hidden=t.last;
                ++revision;
            }
            label="private-"+to_string(revision);
        }
        string state="\"id\":"+quote(id)+",\"state\":"+quote(label)+",\"text\":"+
            (label=="generated"?quote(known):label=="equipment-key"?quote(id):"null");
        if(state!=previous){
            emit("\"event\":\"edit\",\"stage\":"+quote(stage)+","+state);
            previous=state;
        }
    }catch(...){}
}
struct Batch;
static thread_local Batch *current=nullptr;
struct Batch {
    Batch *parent=current;
    const char *panel;
    string id,rows;
    int count=0,expected=-1;
    bool partial=false;
    bool snapshot=false;
    Batch(const char *p,string_view equipment) noexcept:panel(p){
        current=this;
        try{id=equipment;}catch(...){partial=true;}
    }
    Batch(const Batch&)=delete;
    void add(string_view asset,string_view original,string_view shown,bool control,
             int selected=-1,int index=-1,int total=-1) noexcept {
        if(!active || !panel)return;
        if(count>=4096 || rows.size()>1024*1024){partial=true;return;}
        try{
            if(total>=0){
                if(index!=count || (expected>=0 && expected!=total))partial=true;
                expected=total;
            }
            string item="{\"row\":"+to_string(index<0?count:index)+",\"control\":"+(control?"true":"false")+
                ",\"asset\":"+quote(asset)+",\"original\":"+quote(original)+",\"title\":"+quote(shown)+
                ",\"selected\":"+(selected<0?"null":selected?"true":"false")+"}";
            if(count)rows+=',';
            rows+=item;++count;
        }catch(...){partial=true;}
    }
    ~Batch() noexcept {
        current=parent;
        if(!panel || !active)return;
        try{
            emit(string(snapshot?"\"event\":\"list\"":"\"event\":\"draw\"")+",\"panel\":"+quote(panel)+",\"id\":"+quote(id)+
                ",\"expected\":"+to_string(expected)+",\"partial\":"+
                (partial || expected<0 || count!=expected?"true":"false")+
                ",\"rows\":["+rows+"]");
        }catch(...){}
    }
};
// The native row array can contain more items than were submitted for drawing.
// Keep it separate and never infer a translated title or a selection from it.
void modelList(Batch &batch,const upgrade::Rows &live) noexcept {
    if(!upgrade::sane(live)){batch.partial=true;return;}
    batch.expected=live.count;
    if(batch.count==live.count && !batch.partial)return;
    Batch native(batch.panel,batch.id);
    native.snapshot=true;
    native.expected=live.count;
    for(int i=0;i<live.count && i<4096;++i){
        const auto &t=live.data[i].text;
        native.add(t.second.view(),t.first.view(),t.first.view(),i==0);
    }
}
void iconList(Batch &batch,const match::IconRows &live) noexcept {
    if(!icontitle::inList(live,live.data)){batch.partial=true;return;}
    batch.expected=live.count;
    if(batch.count==live.count && !batch.partial)return;
    Batch native("icons",batch.id);
    native.snapshot=true;
    native.expected=live.count;
    for(int i=0;i<live.count;++i){
        const auto &r=live.data[i];
        native.add(r.icon.text.view(),r.title.view(),r.title.view(),r.weight==match::special);
    }
}
static thread_local const GameText *source=nullptr;
void draw(void *widget,const GameText *title,const GameText *model,const void *weight){
    if(active && widget){
        auto id=model?model->view():string_view{};
        auto add=[&](Batch &b){
            b.add(id,source?source->view():string_view{},title?title->view():string_view{},id.empty());
        };
        if(current && current->panel && string_view(current->panel)!="icons")add(*current);
        else {Batch single("model-row",{});add(single);}
    }
    ui.draw(widget,title,model,weight);
}
void icon(string_view id,const match::IconRows &list,const match::IconRow *row,
          const match::IconRow &view,bool selected) noexcept {
    if(!active || !icontitle::inList(list,row))return;
    auto add=[&](Batch &b){
        b.add(view.icon.text.view(),row->title.view(),view.title.view(),row->weight==match::special,
            selected,int(row-list.data),list.count);
    };
    if(current && current->panel && string_view(current->panel)=="icons" && current->id==id)add(*current);
    else {Batch single("icons",id);add(single);}
}
}
