import type {Edition} from "./unidic";

// Search results remain usable when the local analysis files are absent.
export const titles:Record<string,string> = {
  chuko:"中古和文", jodai:"上代語", waka:"和歌", kanbunkei:"漢文系",
  "chusei-bungo":"中世文語", "chusei-kougo":"中世口語",
  "kinsei-bungo":"近世文語", "kinsei-edo":"近世江戸口語", "kinsei-kamigata":"近世上方口語",
  "kindai-bungo":"近代文語", qkana:"旧仮名口語", novel:"近現代口語小説",
};
export const credit = '国立国語研究所「通時コーパス」プロジェクト・小木曽智信';
export const license = 'https://creativecommons.org/licenses/by-nc-sa/4.0/deed.ja';
export const stem = (name:string) => 'unidic-' + name + '-v202612';
export const source = (name:string) => 'https://unidic.ninjal.ac.jp/archive/' + stem(name);
export const notice = (name:string) => '/unidic/' + stem(name) + '.txt';

export async function editions(): Promise<Edition[]> {
  const response = await fetch('/unidic/index.json', {cache:'no-cache'});
  if (response.status === 404 || response.headers.get('content-type')?.includes('text/html')) return [];
  if (!response.ok) throw Error("Could not load UniDic catalog");
  const rows: Edition[] = await response.json();
  return rows.filter(e => /^[a-z-]+$/.test(e.name) && e.bytes > 0 && e.expanded > 0);
}
