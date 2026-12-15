import { readdirSync, readFileSync } from "node:fs";

// Ship just the spellings used for local segmentation, without the editorial
// notes, scans, definitions or any dependence on a running dictionary server.
const directory = new URL("../data/editorial/", import.meta.url);
const read = (file: string) => readFileSync(new URL(file, directory), "utf8");

interface Paradigm {
  stem: string;
  endings: string[];
}

export function readingForms() {
  const forms = new Set<string>();
  function addParadigm({ stem, endings }: Paradigm) {
    for (const ending of endings) {
      const suffix = ending.replace(/[ァ-ヶ]/g, c => String.fromCharCode(c.charCodeAt(0) - 96));
      forms.add(stem + suffix);
    }
  }

  for (const file of readdirSync(directory).sort()) {
    if (!/^genkai-image-\d+\.json$/.test(file)) continue;
    const entries: Record<string, { paradigm?: Paradigm }> = JSON.parse(read(file)).entries;
    for (const entry of Object.values(entries)) {
      if (entry.paradigm) addParadigm(entry.paradigm);
    }
  }
  for (const paradigm of JSON.parse(read("paradigm-forms.json"))) addParadigm(paradigm);
  for (const passage of JSON.parse(read("reader-passages.json"))) {
    for (const form of passage.forms) forms.add(form.text);
  }
  for (const line of read("modern-forms.tsv").trim().split("\n").slice(1)) {
    forms.add(line.split("\t")[2]);
  }

  // Many two-kana inflections coincide with common particles and auxiliaries.
  return [...forms].filter(form => form.length >= 3).sort().join(" ");
}
