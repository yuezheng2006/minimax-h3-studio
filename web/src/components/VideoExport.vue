<script setup>
import { computed, onBeforeUnmount, ref, shallowRef } from 'vue'
import { PhDownloadSimple, PhExport } from '@phosphor-icons/vue'
import { api } from '../api'
import { canShareFile, shareMediaFile } from '../mediaSave'

const props = defineProps({ job: { type: Object, required: true } })
const dialog = ref(null)
const fps = ref('30')
const pending = ref(false)
const error = ref('')
const download = shallowRef(null)
const titleId = computed(() => `export-title-${props.job.id}`)
const size = computed(() => props.job.height >= props.job.width ? '1080 × 1920' : '1920 × 1080')
const ready = computed(() => download.value?.fps === fps.value ? download.value : null)
const canShareVideo = computed(() => canShareFile('video/mp4', `h3_${props.job.id}_1080p.mp4`))
let controller

function releaseDownload() {
  if (download.value) URL.revokeObjectURL(download.value.url)
  download.value = null
}

async function prepare() {
  if (pending.value) return
  const rate = fps.value
  const request = new AbortController()
  controller = request
  pending.value = true
  error.value = ''
  releaseDownload()
  try {
    const blob = await api.exportVideo(props.job.id, rate, request.signal)
    if (request.signal.aborted) return
    const name = `h3_${props.job.id}_1080p${rate === '30' ? '_30fps' : ''}.mp4`
    download.value = {
      fps: rate,
      url: URL.createObjectURL(blob),
      file: new File([blob], name, { type: 'video/mp4' }),
      name,
    }
  } catch (err) {
    if (!request.signal.aborted) error.value = err.message
  } finally {
    pending.value = false
  }
}

async function saveToPhotos() {
  if (!ready.value?.file) return
  error.value = ''
  try {
    await shareMediaFile(ready.value.file)
  } catch (err) {
    error.value = err?.message || 'Could not open share sheet'
  }
}

onBeforeUnmount(() => {
  controller?.abort()
  releaseDownload()
})
</script>

<template>
  <button class="btn small" @click="dialog.showModal()">
    <PhDownloadSimple :size="14" />导出 1080p
  </button>
  <dialog ref="dialog" class="export-dialog" :aria-labelledby="titleId" @click.self="dialog.close()">
    <form class="export-form" @submit.prevent="prepare">
      <h2 :id="titleId">导出 1080p</h2>
      <p class="spec">{{ size }} · MP4</p>
      <label>
        Frame rate
        <select v-model="fps" class="input" :disabled="pending" @change="error = ''">
          <option value="30">30 fps (repeat frames)</option>
          <option value="source">保留原帧率</option>
        </select>
      </label>
      <p v-if="pending" class="spec" role="status">正在准备视频…</p>
      <p v-if="error" class="export-error" role="alert">{{ error }}</p>
      <div class="export-actions">
        <button class="btn" type="button" @click="dialog.close()">关闭</button>
        <template v-if="ready">
          <a class="btn" :class="{ primary: !canShareVideo }" :href="ready.url" :download="ready.name">
            <PhDownloadSimple :size="16" />Download MP4
          </a>
          <button v-if="canShareVideo" class="btn primary" type="button" @click="saveToPhotos">
            <PhExport :size="16" />保存到照片
          </button>
        </template>
        <button v-else class="btn primary" type="submit" :disabled="pending">准备导出</button>
      </div>
    </form>
  </dialog>
</template>

<style scoped>
.small { padding: 4px 11px; font-size: 12px; }
.export-dialog {
  width: min(370px, calc(100vw - 32px)); padding: 0;
  border: 1px solid var(--line); border-radius: var(--r-card); box-shadow: var(--shadow);
  background: var(--surface); color: var(--text);
}
.export-dialog::backdrop { background: rgb(0 0 0 / 45%); }
.export-form { display: grid; gap: 12px; padding: 20px; }
h2 { margin: 0; font-size: 17px; }
.spec, .export-error { margin: 0; font-size: 13px; }
.spec { color: var(--text-2); }
.export-error { color: var(--live); }
label { display: grid; gap: 5px; font-size: 13px; }
select { font: inherit; color: inherit; }
.export-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; }
</style>
