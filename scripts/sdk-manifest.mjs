import {readdir,readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {join,relative} from 'node:path';
const root='dist/sdk/v1';
async function files(path){const list=[];for(const entry of await readdir(path,{withFileTypes:true})){const p=join(path,entry.name);if(entry.isDirectory())list.push(...await files(p));else if(entry.name!=='SHA256SUMS')list.push(p)}return list}
const rows=[];for(const path of (await files(root)).sort())rows.push(`${createHash('sha256').update(await readFile(path)).digest('hex')}  ${relative(root,path)}`);
await writeFile(join(root,'SHA256SUMS'),rows.join('\n')+'\n');
