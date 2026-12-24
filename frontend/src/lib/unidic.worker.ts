import {stem} from "./unidicCatalog";
import {openDictionary, type Edition} from "./unidic";

let dictionary: ReturnType<typeof loadDictionary> | undefined;
// One worker per selected edition. Terminating it releases the dictionary.
self.onmessage = async ({data}:MessageEvent<{edition:Edition; text:string; id:number}>) => {
  const {edition,text,id} = data;
  try {
    dictionary ??= loadDictionary(edition);
    const analyze = await dictionary;
    self.postMessage({id, words:analyze(text)});
  } catch {
    dictionary = undefined;
    self.postMessage({id, error:true});
  }
};

async function loadDictionary(edition:Edition) {
  const response = await fetch('/unidic/' + stem(edition.name) + '-1.gz');
  if (!response.ok || !response.body || edition.expanded > 300_000_000) throw Error("Missing dictionary");
  const reader = response.body.pipeThrough(new DecompressionStream('gzip')).getReader();
  const bytes = new Uint8Array(edition.expanded);
  let offset = 0;
  for (;;) {
    const {done,value} = await reader.read();
    if (done) break;
    bytes.set(value,offset);
    offset += value.length;
  }
  if (offset !== bytes.length) throw Error("Incomplete dictionary");
  return openDictionary(bytes.buffer, edition.name);
}
