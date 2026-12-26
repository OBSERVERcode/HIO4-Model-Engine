import {eraFlag,eraCountry} from './flagYears';
import countryNames from './countryNames.json';
import gameFlags from './gameFlags.json';
import unFlag from '../node_modules/flag-icons/flags/4x3/un.svg';
import unknownFlag from '../node_modules/flag-icons/flags/4x3/xx.svg';
const flags=import.meta.glob<string>('../node_modules/flag-icons/flags/4x3/*.svg',{eager:true,query:'?url',import:'default'});
const flag=(code:string)=>code==='un'?unFlag:flags['../node_modules/flag-icons/flags/4x3/'+code.toLowerCase()+'.svg']||unknownFlag;
const iso:Record<string,string>={USA:'US',GER:'DE',ENG:'GB',JAP:'JP',ITA:'IT',FRA:'FR',CHI:'CN',PRC:'CN',POL:'PL',AFG:'AF',ARG:'AR',ARM:'AM',AST:'AU',BEL:'BE',BOS:'BA',BRA:'BR',BUL:'BG',CAN:'CA',CHL:'CL',CZE:'CZ',DEN:'DK',EST:'EE',FIN:'FI',GEO:'GE',GRE:'GR',HOL:'NL',HUN:'HU',IND:'IN',RAJ:'IN',IRQ:'IQ',JPN:'JP',KEN:'KE',KOR:'KR',LAT:'LV',LBA:'LY',LIT:'LT',MAL:'MY',MAN:'CN',MOL:'MD',MOR:'MA',NOR:'NO',PAK:'PK',ROM:'RO',SAU:'SA',SER:'RS',SIA:'TH',SLO:'SK',SPR:'ES',SWE:'SE',SYR:'SY',TAI:'TW',TUN:'TN',TUR:'TR',UAE:'AE',UKR:'UA',VIE:'VN'};
const zh=new Intl.DisplayNames(['zh-CN'],{type:'region'}),en=new Intl.DisplayNames(['en'],{type:'region'});
function fallbackCountryInfo(tag:string){
 if(tag==='GEN')return {image:flag('un'),flag:'🇺🇳',zh:'通用',en:'Generic'};
 if(tag==='all')return {image:new URL('./assets/globe.svg',import.meta.url).href,flag:'🌐',zh:'全部国家',en:'All countries'};
 if(tag==='SOV')return {image:new URL('./assets/sov.svg',import.meta.url).href,flag:'🚩',zh:'苏联',en:'Soviet Union'};
 if(tag==='YUG')return {image:flag('xx'),flag:'🏳️',zh:'南斯拉夫',en:'Yugoslavia'};
 const code=iso[tag];
 return {image:flag(code||'xx'),flag:code?[...code].map(c=>String.fromCodePoint(127397+c.charCodeAt(0))).join(''):'🏳️',zh:code?zh.of(code)||tag:tag,en:tag==='USA'?'United States of America':code?en.of(code)||tag:tag};
}

export {unknownFlag};
export const displayCountryTags=Object.keys(gameFlags);
function stripes(colors:string[]){
 const bands=colors.map((c,i)=>`<rect y="${i}" width="4" height="1" fill="#${c}"/>`).join('');
 return 'data:image/svg+xml,'+encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480" viewBox="0 0 4 ${colors.length}" preserveAspectRatio="none">${bands}</svg>`);
}
const historical={imperial:stripes(['000000','ffffff','d00']),fiveColours:stripes(['d52229','f9ce24','194993','ffffff','000000'])};
export function countryInfo(tag:string,project?:Record<string,any>,flagYear?:number){
 const fallback=fallbackCountryInfo(tag);
 if(tag==='GEN'||tag==='all')return {...fallback,short_zh:fallback.zh,short_en:fallback.en};
 const stored=(gameFlags as Record<string,{url:string;zh?:string;en?:string}>)[tag];
 const names=(countryNames as Record<string,{zh:string;en:string;short_zh:string;short_en:string}>)[tag];
 const custom:Record<string,string>|undefined=names?undefined:project?.custom_countries?.find((c:any)=>c.tag===tag);
 const era=eraFlag(tag,flagYear);
 const dated=era==='imperial'||era==='fiveColours'?historical[era]:era?flag(era):undefined;
 const result={...fallback,...names,...custom,image:custom?.image||(dated!==unknownFlag&&dated)||stored?.url||fallback.image,
   zh:custom?.zh||names?.zh||stored?.zh||fallback.zh,en:custom?.en||names?.en||stored?.en||fallback.en};
 return {...result,short_zh:result.short_zh||result.zh,short_en:result.short_en||result.en,...(!custom&&eraCountry(tag,flagYear))};
}

export function countryLabel(tag:string,language:'zh'|'en'='zh',project?:Record<string,any>){const c=countryInfo(tag,project);return `${tag==='all'?'':tag+' '}${language==='en'?c.en:c.zh}`;}

export function countryShortName(tag:string,project?:Record<string,any>,language:'zh'|'en'='zh'){const c=countryInfo(tag,project);return language==='zh'?c.short_zh:c.short_en;}
