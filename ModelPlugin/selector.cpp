// UI-only adapter for HOI4 1.20.2.1. No simulation, save or order changes.
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shlobj.h>
#include <shellapi.h>
#include <bcrypt.h>
#include <cstdio>
#include <cwchar>
#include <atomic>
#include "MinHook.h"
#include <tuple>
#include <map>
#include "rules.hpp"
#include "match.hpp"
#include "linking.hpp"
#include "role_change.hpp"
#include "checkbox.hpp"
#include "role_title.hpp"
#include "icon_title.hpp"
#include "draft_name.hpp"
#include "pick_name.hpp"
#include "model_filter.hpp"
    #include "ab.hpp"
#include <filesystem>
#include <fstream>

namespace {
using namespace hio4;
HMODULE plugin;
Ui ui{};
std::filesystem::path home,logPath,workshopRoot;
std::atomic<unsigned> samples[3]{};
void logLine(const char* line) {
    if(auto f=_wfopen(logPath.c_str(),L"ab")){
        std::fprintf(f,"%s\n",line);
        std::fclose(f);
    }
}
#include "trace.hpp"
#include "stages.hpp"
    void displayCard(void* item,const GameText* title,const GameText* entity,const void* priority){
    
    Ui observedUi=ui;
    observedUi.draw=trace::draw;
    auto previousTitle=trace::source;
    trace::source=title;
    auto status=render(observedUi,item,title,entity,priority);
    trace::source=previousTitle;
    if(samples[static_cast<unsigned>(status)].fetch_add(1)<12){
        char row[350]{};
        auto id=entity ? entity->view() : string_view{};
        std::snprintf(row,sizeof row,"%s model=%.*s",
            status==Result::localized?"localized":status==Result::fallback?"missing translation":"unchanged",
            int(id.size()>240 ? 240 : id.size()),id.empty()?"":id.data());
        logLine(row);
    }
}
#include "upgrade_runtime.inc"
bool exactBuild(const wchar_t* path) {
    constexpr unsigned char expected[]={
        0xd4,0x58,0x4f,0xda,0xf6,0x59,0x3c,0xa0,0x86,0x96,0x71,0x5c,0x8f,0xb7,0x73,0xa8,0x7b,0xde,0x28,0x72,0x7c,0x92,0xb6,0xb7,0xf7,0x96,0xc9,0xb0,0x1a,0xab,0x16,0xfe};
    HANDLE file=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_DELETE,nullptr,
                            OPEN_EXISTING,FILE_FLAG_SEQUENTIAL_SCAN,nullptr);
    if(file==INVALID_HANDLE_VALUE) return false;
    BCRYPT_ALG_HANDLE alg=nullptr;
    BCRYPT_HASH_HANDLE hash=nullptr;
    unsigned char buf[32768],digest[32];
    bool ok=BCryptOpenAlgorithmProvider(&alg,BCRYPT_SHA256_ALGORITHM,nullptr,0)==0 &&
            BCryptCreateHash(alg,&hash,nullptr,0,nullptr,0,0)==0;
    while(ok){
        DWORD n=0;
        ok=ReadFile(file,buf,sizeof buf,&n,nullptr)!=0;
        if(!ok || !n) break;
        ok=BCryptHashData(hash,buf,n,0)==0;
    }
    ok=ok && BCryptFinishHash(hash,digest,sizeof digest,0)==0 &&
       !std::memcmp(digest,expected,32);
    if(hash) BCryptDestroyHash(hash);
    if(alg) BCryptCloseAlgorithmProvider(alg,0);
    CloseHandle(file);
    return ok;
}
DWORD WINAPI start(void*) {
    wchar_t file[MAX_PATH]{};
    DWORD n=GetModuleFileNameW(nullptr,file,MAX_PATH);
    auto leaf=n && n<MAX_PATH ? std::wcsrchr(file,L'\\') : nullptr;
    if(!leaf || _wcsicmp(leaf+1,L"hoi4.exe")) return 0;
    wchar_t docs[MAX_PATH]{};
    if(FAILED(SHGetFolderPathW(nullptr,CSIDL_PERSONAL,nullptr,SHGFP_TYPE_CURRENT,docs)))return 0;
    try{
        int argc=0;
        auto argv=CommandLineToArgvW(GetCommandLineW(),&argc);
        if(!argv)return 0;
        std::vector<std::wstring> args(argv,argv+argc);
        LocalFree(argv);
        auto game=std::filesystem::path(file).parent_path();
        home=workshop::userHome(docs,game,args);
        workshopRoot=game.parent_path().parent_path()/"workshop/content/394360";
    }catch(...){return 0;}
    logPath=home/"hio4_names.log";
    logLine("HIO4 model names 0.9.27-F3.1+12021 | loaded");
    if(!exactBuild(file)){ logLine("disabled | unknown game build"); return 0; }
    auto base=reinterpret_cast<unsigned char*>(GetModuleHandleW(nullptr));
    // CEquipmentModelListItem receives name, model identifier and priority separately.
    auto card=base+0x1e59ad0;
    auto translate=base+0x22b8a70;
    auto releasePair=base+0x120de0;
    if(std::memcmp(card,"\x48\x89\x5c\x24\x10\x55\x56\x57\x41\x54\x41\x55\x41\x56\x41\x57",16) ||
       std::memcmp(translate,"\x48\x89\x6c\x24\x18\x48\x89\x74\x24\x20",10) ||
       std::memcmp(releasePair,"\x40\x53\x48\x83\xec\x20\x48\x8b\x51\x38",10)){
        logLine("disabled | incompatible UI functions"); return 0;
    }
    HMODULE pinned=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN|GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
                          reinterpret_cast<LPCWSTR>(plugin),&pinned)) return 0;
    
    trace::start(std::filesystem::path(logPath).parent_path()/"HIO4Log");
    logLine(trace::active?"stage-trace | schema=2 enabled":"designer-trace | inactive");
    void* original=nullptr;
    auto state=MH_Initialize();
    if(state==MH_OK) state=MH_CreateHook(card,reinterpret_cast<void*>(&displayCard),&original);
    if(state==MH_OK){
        ui={reinterpret_cast<Draw>(original),reinterpret_cast<Translate>(translate),
            reinterpret_cast<Release>(releasePair)};
        state=MH_EnableHook(card);
    }
    if(state!=MH_OK){logLine(MH_StatusToString(state));return 0;}
    logLine("ready | equipment model labels | native order");
    const bool ready=button::attach(base);
    logLine(ready && button::division::attachPicker(base) ? "ready | division picker B-2f" : "disabled | division picker");
    logLine(ready?"ready | ordinary model + default icon, production subtitle, default checkbox 0.9.27-F3.1+12021":"disabled | upgrade adapter, labels still active");
    const bool matchReady=ready && button::attachMatch(base);
    logLine(matchReady?"ready | designer equipment match + localized icon names 0.9.27-F3.1+12021":"disabled | designer equipment match");
    const bool links=matchReady && button::bridge::install();
    logLine(links?"ready | model to icon 0.9.27-F3.1+12021":"disabled | model to icon");
    logLine(links && button::bridge::installNames()?"ready | draft name policy 0.9.27-F3.1+12021":"disabled | draft name policy");
    logLine(links && button::bridge::installViews()?"ready | stage previews 0.9.27-F3.1+12021":"disabled | stage previews");
    logLine(links && button::bridge::installOrdinary()?"ready | ordinary live preview and save 0.9.27-F3.1+12021":"disabled | ordinary live preview and save");
    logLine(links && button::bridge::installRefresh()?"ready | C2 after designer refresh":"disabled | C2 end refresh");
    return 0;
}
}
BOOL WINAPI DllMain(HINSTANCE instance,DWORD reason,LPVOID){
    if(reason==DLL_PROCESS_ATTACH){
        plugin=instance;
        if(HANDLE task=CreateThread(nullptr,0,start,nullptr,0,nullptr)) CloseHandle(task);
    }
    return TRUE;
}




