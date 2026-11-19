<script lang="ts">
import MarkdownIt from 'markdown-it'

const markdown = new MarkdownIt({ html: false, breaks: true, linkify: true })
markdown.renderer.rules.table_open = () => '<div class="markdown-table"><table>\n'
markdown.renderer.rules.table_close = () => '</table></div>\n'
markdown.renderer.rules.link_open = (tokens, index, options, _env, renderer) => {
  tokens[index].attrSet('target', '_blank')
  tokens[index].attrSet('rel', 'noopener noreferrer')
  return renderer.renderToken(tokens, index, options)
}
</script>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ source: string }>()
const content = computed(() => markdown.render(props.source))
</script>

<template>
  <div class="chat-markdown" v-html="content" />
</template>

<style scoped>
.chat-markdown { min-width: 0; overflow-wrap: anywhere; }
.chat-markdown :deep(> * + *) { margin-block-start: .8em; }
.chat-markdown :deep(:is(h1, h2, h3, h4, h5, h6)) { font-weight: 650; line-height: 1.4; }
.chat-markdown :deep(h1) { font-size: 1.45em; }
.chat-markdown :deep(h2) { font-size: 1.25em; }
.chat-markdown :deep(h3) { font-size: 1.1em; }
.chat-markdown :deep(:is(ol, ul)) { padding-inline-start: 1.5em; }
.chat-markdown :deep(ol) { list-style: decimal; }
.chat-markdown :deep(ul) { list-style: disc; }
.chat-markdown :deep(li + li) { margin-block-start: .25em; }
.chat-markdown :deep(blockquote) {
  border-inline-start: 3px solid var(--line);
  padding-inline-start: .8em;
  color: var(--text-1);
}
.chat-markdown :deep(a) { color: var(--primary); text-decoration: underline; }
.chat-markdown :deep(:is(pre, :not(pre) > code)) {
  background: var(--bg-2);
  border-radius: .4em;
  font-size: .9em;
}
.chat-markdown :deep(:not(pre) > code) { padding: .12em .3em; }
.chat-markdown :deep(pre) { overflow-x: auto; padding: .75em; }
.chat-markdown :deep(pre code) { font-size: inherit; }
.chat-markdown :deep(.markdown-table) { overflow-x: auto; }
.chat-markdown :deep(table) { width: 100%; border-collapse: collapse; }
.chat-markdown :deep(th) { background: var(--bg-2); font-weight: 650; }
.chat-markdown :deep(:is(th, td)) { border: 1px solid var(--line); padding: .38em .6em; }
.chat-markdown :deep(th:not([style])) { text-align: start; }
.chat-markdown :deep(img) { max-width: 100%; height: auto; }
</style>
