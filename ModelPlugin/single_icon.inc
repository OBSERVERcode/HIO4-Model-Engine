// An explicit click on the only visible card may leave the native model
// at Default. Only its independently validated icon is eligible for Save.
inline bool singleIcon(const linking::OrdinaryWindow& session, const linking::Group* group,
                       const upgrade::Rows& rows, string_view selected, string_view prior,
                       const upgrade::Card* prepared, bool freeChange){
    if(!session.pack || !session.picked || session.resetRequested || !prepared ||
       session.pending!=prepared || !freeChange || !prior.empty() || selected.empty() ||
       !upgrade::sane(rows) || rows.count!=2 || rows.data[1].text.second.view()!=selected ||
       !group || !group->autoLink || group->id!=session.pack->equipment)return false;
    const auto* choice=linking::linked(group,selected);
    return choice && !choice->texture.empty() && prepared->texture && prepared->entity &&
           selected==prepared->entity && match::samePath(choice->texture,prepared->texture) &&
           linking::ordinaryTarget(*session.pack,group,selected)==prepared;
}
