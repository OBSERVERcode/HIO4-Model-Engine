#include "pick_name.hpp"
#include "ab.hpp"
#include "role_change.hpp"
#include "checkbox.hpp"
#include <cassert>
#include <iostream>
#include <atomic>
using namespace hio4;
using namespace hio4::linking;
using namespace upgrade;
namespace replay {
alignas(16) unsigned char window[0x14000]{},box[0x300]{};
#include "initial_state.inc"
struct Sim {
    InitialName initial{};
    AirName air{};
    SameRole same{};
    unsigned char* win{window};
    const Group* defaults{};
    bool selecting{},blank{true};
    RoleCommit commit{};
    RoleChange role{};
    pickname::Mode mode{pickname::Mode::replace};
} designer;
bool updating{};
unsigned char* refreshing{};
pickname::Track track{};
pickname::Expected buffer,display;
std::string_view icon;
int renders{},picks{};
GameText txt(string_view v){GameText t{};t.external=v.data();t.length=v.size();t.capacity=128;return t;}
GameText& selection(unsigned char* panel){return *reinterpret_cast<GameText*>(panel+0x690);}
GameText& panelDefault(unsigned char* panel){return *reinterpret_cast<GameText*>(panel+0x90);}
template<class T>T get(const void* p,size_t offset){
    T v;std::memcpy(&v,static_cast<const unsigned char*>(p)+offset,sizeof v);return v;
}
bool owned(const void*){return true;}
bool enabledPack(){return true;}
string_view equipmentId(const void*){return designer.defaults->id;}
void logLine(const char*){}
void logEvent(const char*,string_view,string_view,string_view){}
Api api{nullptr,nullptr,[](GameText* t,const char* key,void*,int){
    *t=txt(string_view(key)=="H4_PICK_D2_USA_B92AE339CF8A15"?"M109A2":"M1 埃勃拉姆斯");
    return t;
},[](TextPair*){}};
void setDraftText(unsigned char* b,const GameText& text){
    assert(buffer.decode(text.view()));
    pickname::EditText edit{};
    auto* data=buffer.values.data();
    std::memcpy(edit.storage,&data,sizeof data);
    edit.length=buffer.size;edit.capacity=96;
    std::memcpy(b+0xb0,&edit,sizeof edit);
}
void refreshBox(unsigned char* b){
    assert(b==box);
    display=buffer;
    ++renders;
}
constexpr unsigned nameSampleLimit=8192;
uint64_t GetTickCount64(){return 1200;}
void updatePickName(unsigned char*,const Group*,string_view,const Pair* = nullptr);
#include "pick_name.inc"
void pick(void* control,const GameText* input){
    assert(control==window+0x12198);
    selection(window+0x12190)=*input;
    ++picks;
}
void linkSpecial(unsigned char*,string_view id){
    designer.role.cancel();designer.commit={};
    designer.same={};
    if(auto* pair=linked(designer.defaults,id))icon=pair->texture;
}
#define C2_REPLAY
#include "actions.inc"
#include "initial_name.inc"
#include "test_initial.inc"
#include "test_same.inc"
#include "single_icon.inc"
#include "test_single.inc"
#include "test_role_pool.inc"
#include "test_component.inc"
void run(){
    soviet=false;
    auto* panel=window+0x12190;
    auto* b=box;
    std::memcpy(window+0x10460,&b,sizeof b);
    Row models[2]{};
    Rows list{models,2,2,&models};
    std::memcpy(panel+0x58,&list,sizeof list);
    auto* mbt=findGroup("modern_tank_chassis_7");
    auto* spg=findGroup("modern_tank_artillery_chassis_7");
    designer.role.begin(mbt,false);
    originalRefresh=[](unsigned char* self)->uintptr_t{
        assert(refreshing==self-0x28);
        designer.commit.pending=designer.defaults;
        assert(window==refreshing);setDraftText(box,txt("uttnh_named_modern_"));
        display=buffer;
        return 42;
    };
    for(auto* g:{spg,mbt,spg,mbt,spg}){
        designer.defaults=g;
        assert(designer.role.observe(g,false));
        const auto& card=g->cards[0];
        panelDefault(panel)=models[1].text.second=txt(card.entity);
        assert(refreshDesigner(window+0x28)==42);
        assert(!selection(panel).length && icon==card.texture);
        pickname::Expected expected{};
        assert(expected.decode(g==spg?"M109A2":"M1 埃勃拉姆斯"));
        assert(display.size==expected.size && std::equal(display.values.begin(),display.values.begin()+display.size,expected.values.begin()));
    }
    assert(renders==5 && picks==5);
    GameText empty{};
    for(int i=0;i<8;++i){
        assert(handleCheckbox(panel+8,&empty,0x1e5fcb7));
        assert(defaultMatches(spg->cards[0],selection(panel),panelDefault(panel),i%2==1));
    }
    assert(renders==13 && picks==13);
    assert(!handleCheckbox(panel+8,&empty,0x1820cbb));
    designer.mode=pickname::Mode::protect;
    designer.blank=false;
    assert(handleCheckbox(panel+8,&empty,0x1e5fcb7) && renders==13);
    std::cout<<"C2 simulated refresh -> pick -> icon -> title -> display: 5 switches, 8 toggles, protection PASS\n";
}
}
int main(){replay::testInitial();replay::testSame();replay::testSingleIcon();replay::testRolePool();replay::testComponent();}

