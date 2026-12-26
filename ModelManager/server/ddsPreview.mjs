import {deflateSync} from 'node:zlib';
import {createHash} from 'node:crypto';

function color565(value) {
  const r=(value>>11)&31,g=(value>>5)&63,b=value&31;
  return [Math.round(r*255/31),Math.round(g*255/63),Math.round(b*255/31),255];
}
function palette(c0,c1,opaque) {
  const a=color565(c0),b=color565(c1);
  if(c0>c1||opaque)return [a,b,[...a.slice(0,3).map((v,i)=>Math.round((2*v+b[i])/3)),255],[...a.slice(0,3).map((v,i)=>Math.round((v+2*b[i])/3)),255]];
  return [a,b,[...a.slice(0,3).map((v,i)=>Math.round((v+b[i])/2)),255],[0,0,0,0]];
}
function crc32(bytes) {
  let crc=0xffffffff;
  for(const byte of bytes){crc^=byte;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}
  return (crc^0xffffffff)>>>0;
}
function chunk(type,data) {
  const name=Buffer.from(type,'ascii'),size=Buffer.alloc(4),crc=Buffer.alloc(4);
  size.writeUInt32BE(data.length);crc.writeUInt32BE(crc32(Buffer.concat([name,data])));
  return Buffer.concat([size,name,data,crc]);
}
function png(width,height,rgba) {
  const header=Buffer.alloc(13);header.writeUInt32BE(width,0);header.writeUInt32BE(height,4);header[8]=8;header[9]=6;
  const raw=Buffer.alloc(height*(1+width*4));
  for(let y=0;y<height;y++)rgba.copy(raw,y*(1+width*4)+1,y*width*4,(y+1)*width*4);
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',header),chunk('IDAT',deflateSync(raw)),chunk('IEND',Buffer.alloc(0))]);
}
// Image content is the cache key. A replaced DDS at the same path must change
// immediately, even if its length and modification time are unchanged.
const decoded=new Map();
const limit=48*1024*1024;
let used=0;
export function ddsToPng(bytes) {
  const key=createHash('sha256').update(bytes).digest('hex');
  const hit=decoded.get(key);
  if(hit){
    decoded.delete(key);
    decoded.set(key,hit);
    return hit;
  }
  const value=decode(bytes);
  if(value.length<=limit){
    while(used+value.length>limit||decoded.size>=512){
      const oldest=decoded.keys().next().value;
      used-=decoded.get(oldest).length;
      decoded.delete(oldest);
    }
    decoded.set(key,value);
    used+=value.length;
  }
  return value;
}
function decode(bytes) {
  if(bytes.length<128||bytes.toString('ascii',0,4)!=='DDS ')throw Error('图标不是有效 DDS');
  const height=bytes.readUInt32LE(12),width=bytes.readUInt32LE(16);
  if(!width||!height||width>4096||height>4096)throw Error('DDS 图标尺寸无效');
  // Legacy RGB DDS with four byte-aligned channels. Respect row padding.
  const flags=bytes.readUInt32LE(80);
  if((flags&0x40) && !(flags&4) && bytes.readUInt32LE(88)===32){
    const r=bytes.readUInt32LE(92),g=bytes.readUInt32LE(96),b=bytes.readUInt32LE(100),a=bytes.readUInt32LE(104);
    const bgra=r===0xff0000 && b===0xff;
    if(g!==0xff00 || !(bgra || (r===0xff && b===0xff0000)) ||
        ((flags&1) && a!==0xff000000))throw Error('不支持该 DDS 通道掩码');
    const declared=(bytes.readUInt32LE(8)&8)?bytes.readUInt32LE(20):width*4;
    // Some single-level icons store total pixel bytes in dwPitchOrLinearSize
    // with DDSD_PITCH set. Accept only an exact, tightly packed payload.
    const pitch=declared===width*height*4 && bytes.length===128+declared &&
      bytes.readUInt32LE(28)<=1 ? width*4 : declared;
    if(pitch<width*4 || bytes.length<128+pitch*height)throw Error('DDS 图标数据不完整');
    const rgba=Buffer.alloc(width*height*4);
    for(let y=0;y<height;y++)for(let x=0;x<width;x++){
      const src=128+y*pitch+4*x,dst=(y*width+x)*4;
      rgba[dst]=bytes[src+(bgra?2:0)];
      rgba[dst+1]=bytes[src+1];
      rgba[dst+2]=bytes[src+(bgra?0:2)];
      rgba[dst+3]=(flags&1)?bytes[src+3]:255;
    }
    return png(width,height,rgba);
  }
  const format=bytes.toString('ascii',84,88),blockSize=format==='DXT1'?8:format==='DXT3'||format==='DXT5'?16:0;
  if(!blockSize)throw Error(`暂不支持 ${format.trim()||'未压缩'} DDS 图标预览`);
  const blocksX=Math.ceil(width/4),blocksY=Math.ceil(height/4);
  if(bytes.length<128+blocksX*blocksY*blockSize)throw Error('DDS 图标数据不完整');
  const rgba=Buffer.alloc(width*height*4);
  for(let by=0;by<blocksY;by++)for(let bx=0;bx<blocksX;bx++){
    const off=128+(by*blocksX+bx)*blockSize,colorOff=off+(blockSize===16?8:0);
    const colors=palette(bytes.readUInt16LE(colorOff),bytes.readUInt16LE(colorOff+2),format!=='DXT1');
    const colorBits=bytes.readUInt32LE(colorOff+4);
    let alphaBits=0n,alphaPalette=[];
    if(format==='DXT5'){
      const a0=bytes[off],a1=bytes[off+1];alphaPalette=[a0,a1];
      for(let j=1;j<=6;j++)alphaPalette.push(a0>a1?Math.round(((7-j)*a0+j*a1)/7):j<=4?Math.round(((5-j)*a0+j*a1)/5):j===5?0:255);
      alphaBits=bytes.readUIntLE(off+2,6);alphaBits=BigInt(alphaBits);
    }else if(format==='DXT3')alphaBits=bytes.readBigUInt64LE(off);
    for(let i=0;i<16;i++){
      const x=bx*4+i%4,y=by*4+Math.floor(i/4);if(x>=width||y>=height)continue;
      const color=colors[(colorBits>>>(2*i))&3],out=(y*width+x)*4;
      rgba[out]=color[0];rgba[out+1]=color[1];rgba[out+2]=color[2];
      rgba[out+3]=format==='DXT5'?alphaPalette[Number((alphaBits>>BigInt(3*i))&7n)]:format==='DXT3'?Number((alphaBits>>BigInt(4*i))&15n)*17:color[3];
    }
  }
  return png(width,height,rgba);
}
