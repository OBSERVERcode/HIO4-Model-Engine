export function HostBadge({label}:{label?:string}){
 return label?<span className="position-host-badge" title={label} role="img" aria-label={label}/>:null;
}
