namespace iconTests {
static int releases{};
static string_view response;
GameText *resolve(GameText *out,const char *,void *,int){*out=txt(response);return out;}
void release(TextPair *){++releases;}
}
void testIconTitles(){
 using namespace icontitle;
 static_assert(pickerPriority(199099)==199099000 && pickerPriority(198099)==198099000);
 static_assert(pickerPriority(199099)>199098000);
 Ui mock{nullptr,iconTests::resolve,iconTests::release};
 int seen=0,distinct=0,designer=0;
 for(auto &g:groups){
  soviet=g.sov;
  for(auto &card:g.cards){
   if(card.texture.empty())continue;
   ++seen;
   match::IconRow rows[3]{};
   auto &item=rows[1];
   item.weight=199099000;
   item.icon.valid=1; item.icon.kind=1; item.icon.texture=&item;
   item.icon.text=txt(card.texture); item.title=txt("unmodified");
   match::IconRows list{rows,3,2};
   assert(inList(list,&item) && !inList(list,rows+2) && !inList({},&item));
   auto key=keyForRow(&g,item);
   assert(!key.empty());
   auto first=std::find_if(g.cards.begin(),g.cards.end(),[&](auto &c){return match::samePath(c.texture,card.texture);});
   assert(first!=g.cards.end() && key==keyFor(first->entity));
   if(&*first==&card){++distinct;if(!lookup(g.id))++designer;}
   soviet=!g.sov;
   assert(keyForRow(&g,item).empty());
   soviet=g.sov;
   int drawn=0;
   for(auto label:{"F/A-18 大黄蜂","F/A-18 Hornet"}){
    iconTests::response=label;
    assert(withTitle(mock,item,key,[&](auto &view){
     ++drawn;
     assert(view.title.view()==label && view.icon.texture==&item &&
       view.icon.text.view()==card.texture && view.weight==item.weight);
    }));
   }
   for(string_view missing:{key,string_view{},string_view("$invalid$")}){
    iconTests::response=missing;
    assert(!withTitle(mock,item,key,[&](auto &){++drawn;}));
   }
   assert(drawn==2 && item.title.view()=="unmodified");
   item.weight=match::special;
   assert(keyForRow(&g,item).empty());
   item.weight=100;
   item.icon.text=txt("not_in_patch.dds");
   assert(keyForRow(&g,item).empty());
  }
 }
 assert(seen==366 && distinct==348 && designer==296 && iconTests::releases==seen*5);
 soviet=false;
 auto *hornet=findGroup("cv_small_plane_airframe_11");
 match::IconRow row{};
 row.icon.kind=1;row.icon.valid=1;row.icon.texture=&row;
 row.icon.text=txt("GFX\\interface\\equipmentdesigner\\american\\usa_fa18_hornet_icon.dds");
 assert(keyForRow(hornet,row)=="D2_USA_7AD53801F20337");
 assert(keyForRow(findGroup("modern_tank_artillery_chassis_7"),row).empty());
 std::cout<<"Icon titles: 366 links, 348 gallery entries incl. 296 designer, languages + fallback, match row preserved PASS"<<std::endl;
}
