// Desktop development runs from this worktree. Only the web assets are generated.
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {existsSync,readFileSync,readdirSync,writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';

const root=resolve(import.meta.dirname,'..');
export function refreshFrontend(){
  const hash=createHash('sha256');
  function add(name){
    hash.update(name).update('\0').update(readFileSync(join(root,name))).update('\0');
  }
  for(const name of ['package.json','package-lock.json','vite.config.ts','tsconfig.json','index.html'])add(name);
  for(const dir of ['src','public','shared']){
    const entries=readdirSync(join(root,dir),{recursive:true,withFileTypes:true});
    for(const file of entries.filter(f=>f.isFile()).map(f=>join(f.parentPath,f.name).slice(root.length+1)).sort())add(file);
  }
  const fingerprint=hash.digest('hex');
  const marker=join(root,'dist','.development-inputs');
  const page=join(root,'dist','index.html');
  if(existsSync(marker)&&readFileSync(marker,'utf8')===fingerprint&&existsSync(page)
      &&[...readFileSync(page,'utf8').matchAll(/(?:src|href)="\/([^"]+)"/g)].every(m=>existsSync(join(root,'dist',m[1]))))return false;
  execFileSync(process.env.ComSpec||'cmd.exe',['/d','/c','npm.cmd run build'],{
    cwd:root,windowsHide:true,encoding:'utf8',timeout:180000,maxBuffer:8*1024*1024
  });
  writeFileSync(marker,fingerprint);
  return true;
}
