declare global {
 interface Window {
  desktopPreferences?:{load:()=>Promise<Record<string,string|null>>;set:(key:string,value:string|null)=>void};
 }
}
export async function initializePreferences(){
 try{
  const stored=await window.desktopPreferences?.load();
  for(const [key,value] of Object.entries(stored||{})){
   if(value===null)localStorage.removeItem(key);
   else localStorage.setItem(key,value);
  }
 }catch{/* Browser previews and older hosts use local storage. */}
}
export function savePreference(key:string,value:string|null){
 window.desktopPreferences?.set(key,value);
 if(value===null)localStorage.removeItem(key);
 else localStorage.setItem(key,value);
}
