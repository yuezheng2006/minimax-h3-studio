<script setup>
import { computed, ref, toRefs, watch } from 'vue'
import { useDraft, useJobSubmission, fileFrom } from '../../composables/useGeneration'
import AudioUpload from '../AudioUpload.vue'
import FormFooter from './FormFooter.vue'
const props = defineProps({ asr: Object, audioModel: String, ready: Boolean })
const emit = defineEmits(['created'])
const choice = computed(() => props.asr?.models?.find((m) => m.id === props.audioModel))
const draft = useDraft(`asr.${props.audioModel}`, { language: 'auto', timestamps: 'word' })
const { language, timestamps } = toRefs(draft)
const media = ref(null)
const { seed, submitting, error, send } = useJobSubmission(emit)
const labels = { none: '仅文本', word: '逐词对齐', segment: '字幕时间段' }
const canSubmit = computed(() => props.ready && !submitting.value && media.value)
watch(choice, (c) => { if (c && !c.timestamps.includes(timestamps.value)) timestamps.value = c.timestamps[0] })
function submit() {
  if (!canSubmit.value) return
  const body = new FormData()
  Object.entries({ kind: 'asr', audio_model: props.audioModel, language: language.value, timestamps: timestamps.value }).forEach(([k, v]) => body.append(k, v))
  body.append('media', media.value)
  return send(body)
}
async function reuse(job) {
  language.value = job.audio_options?.language || 'auto'; timestamps.value = job.audio_options?.timestamps || 'none'
  try { media.value = await fileFrom(job.input_media_url, job.input_media) } catch (e) { error.value = e.message }
}
defineExpose({ reuse })
</script>
<template>
  <form class="generation-form" @submit.prevent="submit">
    <div class="field composer-attachment"><span class="field-label">音频或视频</span><AudioUpload v-model="media" video label="待转写文件" /><p class="help">支持 WAV、MP3、M4A、FLAC、MP4、MOV、WebM 等格式，最长 2 小时、最大 256 MB。视频会自动提取音轨。</p></div>
    <div class="field"><label for="asr-language" class="field-label">语言提示</label><input id="asr-language" v-model="language" class="input" list="asr-languages" placeholder="自动识别、ISO 代码或语言名称" /><datalist id="asr-languages"><option v-for="(label, id) in asr?.languages" :key="id" :value="id">{{ label }}</option></datalist></div>
    <div class="field"><span class="field-label">时间标记</span><div class="chips"><button v-for="t in choice?.timestamps || []" :key="t" type="button" class="chip" :class="{ on: timestamps === t }" :aria-pressed="timestamps === t" @click="timestamps = t">{{ labels[t] }}</button></div>
      <p class="help">Qwen3 Forced Aligner 生成逐词时间戳并据此分组字幕。支持导出 TXT、JSON、逐词 JSON、SRT 和 VTT。</p>
    </div>
    <p class="help">{{ choice?.label }} · audio.cpp · CUDA</p>
    <FormFooter v-model:seed="seed" :seed-visible="false" :ready="ready" :submitting="submitting" :can-submit="!!canSubmit" :error="error" label="开始转写"><span>{{ labels[timestamps] }}</span><span class="muted">上传的文件</span></FormFooter>
  </form>
</template>
