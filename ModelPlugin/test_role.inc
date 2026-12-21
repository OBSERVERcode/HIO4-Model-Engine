void testRole(){
 soviet=false;
 auto *mbt=findGroup("modern_tank_chassis_7");
 auto *spg=findGroup("modern_tank_artillery_chassis_7");
 auto *aa=findGroup("modern_tank_aa_chassis_7");
 assert(mbt && spg && aa && spg->cards.size()==1);
 RoleChange role;
 assert(!role.observe(spg,false));
 role.begin(mbt,false);
 assert(!role.observe(mbt,false) && !role.model && !role.icon);
 assert(role.observe(spg,false) && role.model && role.icon);
 assert(role.model->entity=="H4M_D2_USA_B92AE339CF8A15_entity");
 assert(role.icon->texture=="gfx/interface/equipmentdesigner/american/usa_m109_a2_icon.dds");
 Row models[2]{};
 Rows list{models,2,2,&models};
 models[1].text.second=txt("USA_M1A1F_entity");
 assert(!role.candidate(list));
#include "test_checkbox.inc"
 assert(role.candidate(list)==&models[1].text.second);
 role.model=nullptr;
 assert(!role.observe(spg,false) && !role.model && role.icon);
 match::IconRow icons[2]{};
 icons[0].weight=match::special;
 auto &image=icons[1].icon;
 image.valid=1;image.kind=1;image.texture=&image;
 match::IconRows menu{icons,2,2};
 image.text=txt(mbt->cards[0].texture);
 assert(!role.art(menu));
 image.text=txt(spg->cards[0].texture);
 assert(role.art(menu)==&image);
 role.icon=nullptr;
 assert(!role.observe(spg,false) && !role.model && !role.icon);
 // Icon list arrives first when changing back.
 assert(role.observe(mbt,false));
 image.text=txt(mbt->cards[0].texture);
 assert(role.art(menu)==&image);
 role.icon=nullptr;
 assert(!role.observe(mbt,false) && !role.icon);
 models[1].text.second=txt(mbt->cards[0].entity);
 assert(role.candidate(list));
 assert(role.observe(spg,false) && role.observe(aa,false));
 assert(role.model==&aa->cards[0] && role.icon==&aa->cards[0]);
 role.cancel();
 assert(!role.observe(aa,false) && !role.icon && !role.model);
 assert(role.observe(nullptr,false) && !role.icon && !role.model);
 assert(role.observe(spg,false));
 soviet=true;
 auto *sov=findGroup(spg->id);
 assert(sov && !role.observe(sov,true) && role.last==spg);
 role.begin(findGroup(mbt->id),true);
 assert(role.observe(sov,true) && role.model && !role.icon);
 int n=0;
 for(auto &g:groups){
  if(g.id.ends_with("_equipment"))continue;
  soviet=g.sov;
  role.begin(nullptr,g.sov);
  assert(role.observe(&g,g.sov) && role.model==&g.cards.front());
  assert(bool(role.icon)==!g.cards.front().texture.empty());
  role.cancel();
  assert(!role.observe(&g,g.sov) && !role.model && !role.icon);
  ++n;
 }
 soviet=false;
 std::cout<<"role switches: USA 1980 M1 -> M109A2 -> M1, deferred, repeated, manual, native, owner, no-icon; table="<<n<<std::endl;
}
