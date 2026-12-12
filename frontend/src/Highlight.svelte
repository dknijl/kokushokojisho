<script lang="ts">
 import {highlightParts} from './lib/highlight';
 let {text,positions=[]}:{text:string;positions?:number[][]}=$props();
</script>
{#each highlightParts(text,positions) as part}{#if part.match}<mark>{part.text}</mark>{:else}{part.text}{/if}{/each}
