import {LockClosed16Regular} from '@fluentui/react-icons';
import {Tooltip} from '@fluentui/react-components';
export default function LockStatus({label='官方映射已锁定'}:{label?:string}){
 return <Tooltip content={label} relationship="label"><span className="lock-status" role="img" aria-label={label} tabIndex={0}><LockClosed16Regular/></span></Tooltip>;
}
