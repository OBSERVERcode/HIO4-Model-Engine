// SVG backgrounds preserve Chromium's native scrolling and hold-to-repeat.
// Define colors on html so menus and dialogs outside the app inherit them.
function arrow(color:string, degrees:number){
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 14"><path fill="${color}" transform="rotate(${degrees} 7 7)" d="M1.4 5.1Q.2 3 2.7 3H11.3Q13.8 3 12.6 5.1L8.4 11Q7 13 5.6 11Z"/></svg>`;
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
}

export function applyScrollbarPalette(base:string,dark:boolean){
  const style=document.documentElement.style;
  const values=[1,3,5].map(i=>parseInt(base.slice(i,i+2),16));
  const sign=dark?1:-1;
  for(const [state,step] of [['rest',0],['hover',12]] as const){
    const color='#'+values.map(v=>Math.max(0,Math.min(255,v+sign*step)).toString(16).padStart(2,'0')).join('');
    style.setProperty(`--scroll-${state}`,color);
    for(const [dir,angle] of [['down',0],['left',90],['up',180],['right',270]] as const){
      style.setProperty(`--scroll-${dir}-${state}`,arrow(color,angle));
    }
  }
}
