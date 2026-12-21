export const majors: Record<string,string> = {T:'坦克',A:'飞机',S:'舰艇',V:'车辆',I:'步兵',H:'直升机'};
export const middle: Record<string, [string,string,string][]> = {
 T:[['light','LT','轻型坦克'],['medium','MT','中型坦克'],['heavy','HT','重型坦克'],['modern','MBT','现代主战坦克'],['amphibious','AT','两栖坦克']],
 A:[['carrier','CVAC','舰载飞机'],['light','LAC','轻型飞机'],['medium','MAC','中型飞机'],['heavy','HAC','重型飞机'],['transport','TRA','运输机']],
 S:[['submarine','SS','潜艇'],['destroyer','DD','驱逐舰'],['cruiser','CR','巡洋舰'],['battleship','BB','战列舰'],['carrier','CV','航空母舰']],
 V:[['apc','APC','装甲运兵车'],['ifv','IFV','步兵战车'],['motorized','MOT','摩托化车辆'],['recon','RCV','侦察车辆']],
 I:[['infantry','INF','普通步兵'],['special','SF','特种步兵'],['marine','MAR','海军陆战队']],
 H:[['attack','AH','攻击直升机'],['transport','UH','运输直升机'],['recon','RH','侦察直升机']],
};
export function smallTypes(major:string,sub:string) {
 const entry=middle[major]?.find(r=>r[0]===sub);
 if(!entry)return [];
 const [,code,name]=entry;
 if(major!=='T')return [{code,name}];
 const prefix=name.replace(/主战坦克|坦克/,'');
 return [{code,name},{code:code+'D',name:prefix+'坦克歼击车'},{code:code+'SPG',name:prefix+'自行火炮'},{code:code+'SPAA',name:prefix+'自行防空炮'}];
}
export function smallLabel(major:string,sub:string,value:string) {
 const options=smallTypes(major,sub);
 const found=options.find(r=>r.code===value||r.name===value)||(/歼击|destroyer|TD/i.test(value)?options[1]:/自行火炮|artillery|SPG/i.test(value)?options[2]:/防空|anti_air|SPAA/i.test(value)?options[3]:options[0]);
 return found?`${found.code} ${found.name}`:value;
}
