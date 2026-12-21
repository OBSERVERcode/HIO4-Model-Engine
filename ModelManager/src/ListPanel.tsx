import type {ReactNode} from 'react';
export default function ListPanel({header,children}:{header:ReactNode;children:ReactNode}){
 return <section className="list-panel"><div className="list-panel-search">{header}</div>{children}</section>;
}
