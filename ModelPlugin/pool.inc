// A host may include a chassis pool when querying a role. Discard only our
// incompatible aliases. Never use the presence of an orphan to hide stock.
inline bool misplaced(string_view id, string_view key){
    if(!crossCountry || id.empty())return false;
    if(key.starts_with("H4F_"))return !inherited(id,key);
    return key.starts_with("H4M_H4X_") && !member(linking::findGroup(id),key);
}
inline int isolate(string_view id,upgrade::Rows& rows,Release release){
    if(!crossCountry || !release || !upgrade::sane(rows))return 0;
    const int before=rows.count;
    int dst=1;
    for(int i=1;i<before;++i){
        if(misplaced(id,rows.data[i].text.second.view()))continue;
        if(dst!=i)std::swap(rows.data[dst],rows.data[i]);
        ++dst;
    }
    while(rows.count>dst)release(&rows.data[--rows.count].text);
    return before-dst;
}
