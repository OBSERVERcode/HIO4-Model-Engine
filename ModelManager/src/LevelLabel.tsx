export default function LevelLabel({name,level}:{name:string;level:'I'|'II'|'III'|'IV'|'V'}){return <span className="level-label"><span className="level-badge">{level}</span>{name}</span>;}
