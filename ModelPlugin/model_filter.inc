namespace modelMask {
const stock::Policy &policy(){
    if(ab::active)return ab::active->policy;
    static const stock::Policy native{};
    return native;
}
void run(string_view id,Rows &rows,bool ordinaryWindow,string_view selected){
    const auto &p=policy();
    stock::Report summary{};
    if(selection::enabled()){
        try{summary=selection::designer(id,rows,selected,api.release);}
        catch(...){logLine("selection | designer unavailable");return;}
    }else summary=stock::filter(p,id,rows,api.release);
    int64_t shown=0;
    auto raw=(ordinaryWindow && !ab::active)?0:stock::displayWeights(rows,&shown);
    static std::atomic<unsigned> samples{};
    if(samples++>=500)return;
    char line[480]{};
    std::snprintf(line,sizeof line,
        "filter | %s %s %s id=%.*s source=%u apply=%d before=%d imported=%d other=%d removed=%d after=%d native_default_weight=%lld display_fixed=%lld",
        country(),ordinaryWindow?"ordinary":"designer",p.label(),int(std::min<size_t>(id.size(),160)),id.data(),p.source,int(summary.applied),
        summary.before,summary.imported,summary.other,summary.removed,rows.count-1,static_cast<long long>(raw),static_cast<long long>(shown));
    logLine(line);
}
}
