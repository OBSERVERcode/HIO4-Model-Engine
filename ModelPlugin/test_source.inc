void testSource(const stock::Policy &policy){
 assert(stock::official("medium_armor_entity")==1 && stock::official("USA_heavy_armor_1_entity")==2);
 assert(!stock::official("USA_M1A1F_entity"));
 for(bool sov:{false,true}){
  soviet=sov;
  Row a[5]{};
  a[1].text.second=txt("USA_M1A1F_entity");
  a[2].text.second=txt("medium_armor_entity");
  a[3].text.second=txt("USA_heavy_armor_1_entity");
  a[4].text.second=txt("H4M_D2_FOREIGN_entity");
  Rows rows{a,5,5,&a};
  auto res=stock::filter(policy,"ship_hull_light_6",rows,[](TextPair*){});
  assert(res.applied && res.removed==4 && rows.count==1 && !a[0].text.second.length);
  
  a[1].text.second=txt("USA_M1A1F_entity");rows.count=2;
  stock::filter(policy,"mod_only_equipment",rows,[](TextPair*){});
  assert(rows.count==1 && !a[0].text.second.length);
  Sprite icons[3]{};
  icons[0].text=txt("GFX_generic_light_AAB");
  icons[1].text=txt("GFX_AFG_advanced_heavy_tank_medium");
  icons[2].text=txt("gfx/interface/equipmentdesigner/naval/western_escort_1970_a_icon.dds");
  Pool p[3]{{{},icons},{ {},icons+1 },{ {},icons+2 }};
  Entry entries[3]{{p+2,0,0},{p,0,0},{p+1,0,0}};
  PoolList l{entries,3,3};
  auto ir=iconMask::filter(&l,"ship_hull_light_6",policy,-1);
  assert(ir.applied && ir.removed==1 && l.count==2 && entries[0].pool==p && entries[1].pool==p+1);
 }
 int tested=0;
 for(auto &g:groups){
  soviet=g.sov;
  Row a[5]{};
  a[1].text.second=txt("USA_M1A1F_entity");
  a[2].text.second=txt("medium_armor_entity");
  a[3].text.second=txt("USA_heavy_armor_1_entity");
  a[4].text.second=txt(g.cards[0].entity);
  Rows rows{a,5,5,&a};
  auto res=stock::filter(policy,g.id,rows,[](TextPair*){});
  assert(res.imported==1 && res.removed==3 && rows.count==2 && a[1].text.second.view()==g.cards[0].entity);
  for(auto &c:g.cards){
   if(c.texture.empty())continue;
   Sprite art[4]{};
   art[0].text=txt("GFX_generic_light_AAB");
   art[1].kind=art[2].kind=art[3].kind=1;
   art[1].text=art[2].text=txt(c.texture);
   art[3].text=txt("unapproved.dds");
   Pool p[4]{{{},art},{{},art+1},{{},art+2},{{},art+3}};
   auto sig=std::find_if(std::begin(signatures),std::end(signatures),[&](auto &s){return s.path==c.texture;});
   assert(sig!=std::end(signatures));
   auto *w=&sig->fixed;
   const int count=1;
   std::memcpy(p[2].pad+0x60,&w,sizeof w);
   std::memcpy(p[2].pad+0x6c,&count,sizeof count);
   Entry entries[4]{{p,0,0},{p+1,0,0},{p+2,0,0},{p+3,0,0}};
   PoolList l{entries,4,4};
   auto r=iconMask::filter(&l,g.id,policy,1);
   assert(r.applied && r.imported==1 && r.removed==3 && l.count==1 && entries[0].pool==p+2);
   ++tested;
  }
 }
 assert(tested==366);
 std::cout<<"patch_or_stock: both owners, base + DLC, native default, missing or foreign data, 305 groups, 366 icons PASS"<<std::endl;
 soviet=false;
}
