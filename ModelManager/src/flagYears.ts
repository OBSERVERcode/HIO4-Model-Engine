import type {Row,State} from './api';

function year(value:unknown){
 const n=typeof value==='string'&&/^\d{4}$/.test(value.trim())?Number(value):value;
 return typeof n==='number'&&Number.isInteger(n)&&n>=1800&&n<=2200?n:undefined;
}

export function modelFlagYear(model?:Row,family?:Row){
 return year(model?.first_service_year)??year(model?.pending_family?.first_service_year)??year(family?.first_service_year);
}

export function groupFlagYear(rows:Row[],selected:string|null|undefined,families:Map<string,Row>){
 let latest:number|undefined;
 for(const row of rows){
   const family=families.get(row.family_uid);
   if(row.deleted||family?.deleted)continue;
   const y=modelFlagYear(row,family);
   if(selected&&row.model_uid===selected)return y;
   if(y&&(!latest||y>latest))latest=y;
 }
 return latest;
}

export function sourceYear(state:State,model?:Row){
 return modelFlagYear(model)??(model?.family_uid?modelFlagYear(model,state.families.find(f=>f.family_uid===model.family_uid)):undefined);
}

// Only explicit game tags. RUS is a different vanilla entity. CHI stays separate from PRC.
// Only display labels change. The game tag and assignments remain untouched.
export function eraCountry(tag:string,value:unknown){
 const y=year(value);
 if(!y)return;
 function name(zh:string,en:string,short_zh=zh,short_en=en){return {zh,en,short_zh,short_en};}
 if(tag==='SOV'){
   if(y>=1991)return name('俄罗斯联邦','Russian Federation','俄罗斯','Russia');
   if(y>=1896&&y<1917)return name('俄罗斯帝国','Russian Empire','沙俄','Russian Empire');
   if(y===1917)return name('俄罗斯','Russia');
 }
 if(tag==='GER'){
   if(y>=1949)return name('德意志联邦共和国','Federal Republic of Germany','德国','Germany');
   if(y>=1871&&y<1919)return name('德意志帝国','German Empire');
   if(y>=1919&&y<1933)return name('魏玛共和国','Weimar Republic');
 }
 if(tag==='ITA'&&y>=1946)return name('意大利共和国','Italian Republic','意大利','Italy');
 if(tag==='HUN'&&y>=1957){
   if(y<1989)return name('匈牙利人民共和国',"Hungarian People's Republic",'匈牙利','Hungary');
   if(y<2012)return name('匈牙利共和国','Republic of Hungary','匈牙利','Hungary');
   return name('匈牙利','Hungary');
 }
}

export function eraFlag(tag:string,value:unknown){
 const y=year(value);
 if(!y)return;
 switch(tag){
   case 'PRC':if(y>=1949)return 'cn';break;
   case 'CHI':if(y>=1912&&y<1928)return 'fiveColours';break;
   case 'GER':
     if((y>=1871&&y<1919)||y===1933||y===1934)return 'imperial';
     if((y>=1919&&y<1933)||y>=1949)return 'de';
     break;
   case 'SOV':if((y>=1896&&y<=1917)||y>=1991)return 'ru';break;
   case 'ITA':if(y>=1946)return 'it';break;
   case 'HUN':if(y>=1957)return 'hu';break;
   case 'USA':if(y>=1960)return 'us';break;
 }
}
