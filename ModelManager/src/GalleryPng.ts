// Encode bands in order. A single canvas cannot hold a gallery taller than
// Chromium's canvas limit. PNG dimensions are written once the last band fits.
const crcTable=Uint32Array.from({length:256},(_,value)=>{
 for(let i=0;i<8;i++)value=(value>>>1)^((value&1)?0xedb88320:0);
 return value;
});
function chunk(kind:string,data:Uint8Array){
 const out=new Uint8Array(12+data.length);
 const view=new DataView(out.buffer);
 view.setUint32(0,data.length);
 out.set(new TextEncoder().encode(kind),4);
 out.set(data,8);
 let crc=0xffffffff;
 for(let i=4;i<out.length-4;i++)crc=(crc>>>8)^crcTable[(crc^out[i])&255];
 view.setUint32(out.length-4,~crc);
 return out;
}

export function galleryPng(width:number){
 const stream=new CompressionStream('deflate');
 const writer=stream.writable.getWriter();
 const compressed=new Response(stream.readable).arrayBuffer();
 let height=0;
 return {
   async append(ctx:CanvasRenderingContext2D){
     const h=ctx.canvas.height;
     if(ctx.canvas.width!==width||!h)throw Error('Invalid PNG band');
     const stride=width*4;
     const data=ctx.getImageData(0,0,width,h).data;
     const rows=new Uint8Array((stride+1)*h);
     for(let y=0;y<h;y++){
       // Filter 0 followed by the RGBA bytes.
       rows.set(data.subarray(y*stride,(y+1)*stride),y*(stride+1)+1);
     }
     await writer.write(rows);
     height+=h;
   },
   async finish(){
     await writer.close();
     const header=new Uint8Array(13);
     const view=new DataView(header.buffer);
     view.setUint32(0,width);
     view.setUint32(4,height);
     header.set([8,6],8);
     const blob=new Blob([new Uint8Array([137,80,78,71,13,10,26,10]),
       chunk('IHDR',header),chunk('IDAT',new Uint8Array(await compressed)),chunk('IEND',new Uint8Array())],
       {type:'image/png'});
     return {blob,width,height};
   },
   async abort(){
     await Promise.allSettled([writer.abort(),compressed]);
   }
 };
}
