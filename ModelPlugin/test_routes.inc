void testRoutes(const stock::Policy& policy){
    soviet=false;
    for(auto id:{"FRA_light_armor_0_entity","POL_light_armor_0_entity","SOV_light_armor_entity"}){
        assert(stock::official(id) && !stock::allowedStock("light_tank_chassis_1",id));
    }
    assert(stock::official("GER_medium_armor_2_entity"));
    assert(!stock::allowedStock("medium_tank_destroyer_chassis_1","GER_medium_armor_2_entity"));
    assert(stock::allowedStock("medium_tank_destroyer_chassis_1","USA_medium_tank_destroyer_brigade_0_entity"));
    assert(!stock::allowedStock("medium_tank_chassis_1","USA_medium_sp_artillery_brigade_0_entity"));
    assert(!stock::allowedStock("light_tank_chassis_4","USA_light_armor_426_entity"));
    assert(stock::allowedStock("light_tank_chassis_4","USA_light_armor_entity"));
    assert(stock::allowedStock("small_plane_airframe_5","USA_supersonic_jet_plane_entity"));
    assert(!stock::allowedStock("small_plane_airframe_4","USA_supersonic_jet_plane_entity"));
    assert(!stock::allowedStock("small_plane_airframe_5_1","USA_supersonic_jet_plane_entity"));
    assert(stock::allowedStock("amphibious_tank_chassis_1","USA_amphibious_armor_entity"));
    assert(!stock::allowedStock("amphibious_tank_chassis_1","USA_light_armor_427_entity"));
    assert(!stock::allowedStock("para_tank_chassis_2","medium_armor_entity"));
    assert(!stock::allowedStock("wheeled_tank_chassis_3","ger_luchs_a2_entity"));
    assert(stock::allowedStock("infantry_equipment_1","ENG_army_headquarters_entity"));
    assert(!stock::allowedStock("ship_hull_light_2","PRC_destroyer_entity"));
    soviet=true;
    assert(stock::allowedStock("ship_hull_light_2","PRC_destroyer_entity"));
    assert(stock::allowedStock("light_tank_chassis_1","SOV_light_armor_entity"));
    assert(!stock::allowedStock("light_tank_chassis_1","USA_light_armor_entity"));
    soviet=false;
    Row data[5]{};
    data[1].text.second=txt("FRA_light_armor_0_entity");
    data[2].text.second=txt("USA_light_armor_entity");
    data[3].text.second=txt("POL_light_armor_0_entity");
    data[4].text.second=txt("light_armor_entity");
    Rows rows{data,5,5,&data};
    auto report=stock::filter(policy,"light_tank_chassis_1",rows,[](TextPair*){});
    assert(report.applied && report.imported==0 && report.removed==2 && rows.count==3);
    assert(!data[0].text.second.length && data[1].text.second.view()=="USA_light_armor_entity");
    assert(data[2].text.second.view()=="light_armor_entity");
    assert(stock::filter(policy,"wheeled_tank_chassis_3",rows,[](TextPair*){}).removed==2);
    assert(rows.count==1 && !data[0].text.second.length);
    std::cout<<"Stock routes USA/SOV, shared pools, foreign cards, default control PASS\n";
}
