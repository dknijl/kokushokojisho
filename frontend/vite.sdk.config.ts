import {defineConfig} from 'vite';
import {resolve} from 'node:path';
export default defineConfig({build:{emptyOutDir:false,outDir:'dist/sdk/v1',lib:{entry:{'dictionary-client':resolve('../packages/dictionary-client/src/index.ts'),'kokusho-dictionary':resolve('../packages/dictionary-widget/src/index.ts')},formats:['es'],fileName:(_format,name)=>`${name}.js`},rollupOptions:{output:{chunkFileNames:'[name].js'}}}});
