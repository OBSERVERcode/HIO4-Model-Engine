// Scroll just the tree. scrollIntoView can pan the clipped parent and hide the rail.
export function revealTreeItem(item:Element|null|undefined){
 const tree=item?.closest<HTMLElement>('.nav-tree');
 if(!item||!tree||tree.inert)return;
 const panel=tree.getBoundingClientRect(),rect=item.getBoundingClientRect();
 if(rect.top<panel.top)tree.scrollTop+=rect.top-panel.top;
 else if(rect.bottom>panel.bottom)tree.scrollTop+=rect.bottom-panel.bottom;
}
