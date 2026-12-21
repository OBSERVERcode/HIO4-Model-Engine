bool enabledPack(){
    static thread_local int mode=0;
    if(!mode){
        const bool legacyA=localized("H4_AB_A_22")=="H4_AB_ACTIVE";
        const bool b=localized("H4_AB_B_22")=="H4_AB_ACTIVE";
        const bool current=localized("H4_MM_USA_24")=="H4_MM_ACTIVE";
        const bool previous=localized("H4_MM_USA_23")=="H4_MM_ACTIVE";
        const bool manager=current || previous;
        const bool dual19=localized("H4_UI_DUAL_19")=="H4_DUAL_19_ACTIVE";
        const bool dual21=localized("H4_UI_DUAL_21")=="H4_DUAL_21_ACTIVE";
            const auto marker=localized("H4_CROSS_26");
        if(marker.starts_with("H4X_")){
            mode=-1;
            if(legacyA || b || manager || dual19 || dual21){
                logLine("Cross | conflicting profile markers, disabled");
                return false;
            }
            try{
                auto cfg=std::filesystem::path(logPath).parent_path()/"HIO4Names";
                std::ifstream in(cfg/"cross_26.txt");
                std::string path;
                if(!std::getline(in,path)){logLine("Cross | missing cross_26.txt");return false;}
                auto dir=std::filesystem::path(std::u8string(path.begin(),path.end()));
                auto data=std::make_unique<cross::Registry>();
                if(!dir.is_absolute() || dir.filename()!="hio4" || !data->load(dir,marker)){
                    logLine("Cross | invalid or mismatched native profile");return false;
                }
                cross::registry=std::move(data);
                crossCountry="*";
                ab::active=&cross::registry->inactive;
                mode=3;
                logLine(("Cross | native pools only, profiles="+
                         std::to_string(cross::registry->profiles.size())+" "+marker).c_str());
                return true;
            }catch(...){logLine("Cross | profile load failed");return false;}
        }

        if(legacyA || int(b)+int(dual19)+int(dual21)+int(current)+int(previous)>1){
            mode=-1;logLine("B | legacy A or conflicting packs, adapter disabled");
        }else if(b||manager){
            mode=-1;
            try{
                const auto dir=std::filesystem::path(logPath).parent_path()/"HIO4Names";
                std::ifstream pathfile(dir/(current?"manager_usa_24.txt":manager?"manager_usa.txt":"b_input.txt"));
                std::string file;
                if(!std::getline(pathfile,file)){
                    logLine("AB | no profile paths");return false;
                }
                auto path=std::filesystem::path(std::u8string(file.begin(),file.end()));
                static thread_local std::unique_ptr<ab::Profile> profile;
                auto data=std::make_unique<ab::Profile>();
                if(!path.is_absolute() || path.filename()!="hio4" || !data->load(path,manager)){
                    logLine("AB | invalid registration or config, adapter disabled");return false;
                }
                profile=std::move(data);
                ab::active=profile.get();
                mode=2;
                const auto msg=std::string(manager?"MM | USA":"AB | B input USA")+
                    " groups="+std::to_string(profile->records.size())+
                    " cards="+std::to_string(profile->weights.size())+" ready";
                logLine(msg.c_str());
            }catch(...){logLine("AB | load failed");}
        }else if(dual19 || dual21)mode=1;
    }
    return mode>0;
}
const Rules &profileRules(){return ab::active?ab::active->buttons:rules;}
