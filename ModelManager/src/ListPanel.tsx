import type {ReactNode,HTMLAttributes} from 'react';
export default function ListPanel({header,children,...props}:{header:ReactNode;children:ReactNode}&HTMLAttributes<HTMLElement>){
 return <section {...props} className="list-panel"><div className="list-panel-search">{header}</div>{children}</section>;
}
