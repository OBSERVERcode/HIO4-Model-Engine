// UI data only. Shared sub-unit queries can occur outside the division editor.
namespace trace {
static thread_local const char *scope=nullptr;
struct Context {
    const char *previous=scope;
    explicit Context(const char *tag) noexcept {scope=tag;}
    ~Context(){scope=previous;}
};
void stage(string_view area,string_view evidence,string_view id,string_view model={},
           string_view icon={},string_view key={},string_view text={}) noexcept {
    if(!active || id.empty())return;
    try{
        string fields="\"event\":\"stage\",\"area\":"+quote(area)+",\"source\":"+quote(evidence)+
            ",\"id\":"+quote(id)+",\"model\":"+quote(model)+",\"icon\":"+quote(icon)+
            ",\"key\":"+quote(key)+",\"text\":"+quote(text);
        // Avoid filling the session with identical production repaints.
        static thread_local std::array<string,128> recent{};
        static thread_local std::array<ULONGLONG,128> stamps{};
        auto slot=std::hash<string>{}(fields)%recent.size();
        auto now=GetTickCount64();
        if(recent[slot]==fields && now-stamps[slot]<1500)return;
        stamps[slot]=now;
        recent[slot]=fields;
        emit(fields);
    }catch(...){}
}
void candidates(const upgrade::Rows *rows,string_view id,bool subunit) noexcept {
    if(!active || !rows || (!scope && !subunit) || !rows->data || rows->count<1 ||
       rows->count>rows->capacity || rows->capacity>65536)return;
    const char *area=scope?scope:"subunit-query";
    Batch batch(area,id);
    batch.snapshot=true;
    batch.expected=rows->count;
    for(int i=0;i<rows->count && i<4096;i++){
        const auto &t=rows->data[i].text;
        batch.add(t.second.view(),t.first.view(),t.first.view(),i==0 && !t.second.length);
    }
}
}
