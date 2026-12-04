<script setup>
import { onUnmounted, ref } from 'vue'
import { bytes, fileKey } from '../modelInventory'

defineProps({ files: { type: Array, required: true }, runtimes: { type: Array, default: () => [] } })
const copied = ref(null)
let timer

async function copyUrl(file, event) {
  const text = event.currentTarget.previousElementSibling
  let label = 'Copied'
  try {
    await navigator.clipboard.writeText(file.download_url)
  } catch {
    const selection = window.getSelection()
    const range = document.createRange()
    range.selectNodeContents(text)
    selection.removeAllRanges()
    selection.addRange(range)
    try {
      if (!document.execCommand('copy')) label = 'Selected'
    } catch {
      label = 'Selected'
    }
  }
  copied.value = { key: fileKey(file), label }
  clearTimeout(timer)
  timer = setTimeout(() => { copied.value = null }, 2000)
}

onUnmounted(() => clearTimeout(timer))
</script>

<template>
  <div class="model-files">
    <div v-for="file in files" :key="fileKey(file)" class="model-file">
      <div class="file-heading">
        <span>{{ file.name }}</span>
        <span class="mono file-size">
          <template v-if="!file.ready && file.downloaded">{{ bytes(file.downloaded) }} / </template>{{ bytes(file.size) }}
        </span>
      </div>
      <dl class="file-locations">
        <div v-if="file.location">
          <dt>服务器路径</dt>
          <dd><code class="mono">{{ file.location }}</code></dd>
        </div>
        <div v-if="file.download_url">
          <dt>下载地址</dt>
          <dd class="download-url">
            <code class="mono">{{ file.download_url }}</code>
            <button type="button" class="btn small" :aria-label="`Copy download URL for ${file.name}`" @click="copyUrl(file, $event)">
              <span aria-live="polite">{{ copied?.key === fileKey(file) ? copied.label : 'Copy' }}</span>
            </button>
          </dd>
        </div>
      </dl>
    </div>
    <div v-for="runtime in runtimes" :key="runtime" class="model-file">
      <span>运行时位置</span>
      <code class="mono runtime">{{ runtime }}</code>
    </div>
  </div>
</template>

<style scoped>
.model-files { font-size: 12px; }
.model-file { padding: 7px 0; border-top: 1px solid var(--line); }
.file-heading { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; }
.file-heading span:first-child, code { overflow-wrap: anywhere; }
.file-size { flex-shrink: 0; text-align: right; font-size: 11px; color: var(--muted); }
code { display: block; color: var(--muted); font-size: 11px; }
.runtime { margin-top: 4px; }
.file-locations { display: grid; gap: 5px; margin: 5px 0 0; font-size: 11px; }
.file-locations > div { display: grid; grid-template-columns: 77px minmax(0, 1fr); gap: 6px; }
.file-locations dt { color: var(--muted); }
.file-locations dd { margin: 0; overflow-wrap: anywhere; }
.download-url { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: start; gap: 8px; }
.download-url code { user-select: text; }
.download-url .btn { min-width: 60px; justify-content: center; }
</style>
