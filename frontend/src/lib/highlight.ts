/** PGroonga offsets count Unicode code points, not UTF-16 code units. */
export function highlightParts(text:string,positions:number[][]){
 const chars=Array.from(text);const spans=positions.filter(p=>p.length===2&&p.every(Number.isInteger)&&p[0]>=0&&p[1]>0&&p[0]+p[1]<=chars.length).map(([start,length])=>({start,end:start+length})).sort((a,b)=>a.start-b.start);
 const merged:{start:number;end:number}[]=[];
 for(const span of spans){const last=merged.at(-1);if(last&&span.start<=last.end)last.end=Math.max(last.end,span.end);else merged.push({...span});}
 const result:{text:string;match:boolean}[]=[];let cursor=0;
 for(const span of merged){if(span.start>cursor)result.push({text:chars.slice(cursor,span.start).join(""),match:false});result.push({text:chars.slice(span.start,span.end).join(""),match:true});cursor=span.end;}
 if(cursor<chars.length)result.push({text:chars.slice(cursor).join(""),match:false});return result;
}
