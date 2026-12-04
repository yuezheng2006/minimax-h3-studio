<script setup>
import { computed, ref } from 'vue'
import { PhMicrophoneStage, PhWaveform } from '@phosphor-icons/vue'
import { fileFrom, useDraft, useJobSubmission } from '../../composables/useGeneration'
import AudioUpload from '../AudioUpload.vue'
import TargetVoiceRecorder from '../TargetVoiceRecorder.vue'
import FormFooter from './FormFooter.vue'

const props = defineProps({ tool: String, config: Object, ready: Boolean })
const emit = defineEmits(['created'])
const isCover = computed(() => props.tool === 'cover')
const draft = useDraft(props.tool, { sourceType: 'mix', vocalGainDb: null, task: 'lyrics', original: '', replacement: '', instruction: '', timbre: '' })
const media = ref(null)
const reference = ref(null)
const { seed, submitting, error, send } = useJobSubmission(emit)
const editLabels = {
  lyrics: ['替换歌词', '清唱音频'],
  timbre: ['转换说话音色', '说话录音'],
  extract: ['提取歌声', '歌曲或混合音频'],
  enhance: ['清理语音', '说话录音'],
  custom: ['自定义指令', '音频片段'],
}
const tasks = computed(() => props.config?.tasks || {})
const task = computed(() => tasks.value[draft.task] || tasks.value.lyrics)
const instructionKey = computed(() => draft.task === 'timbre' ? 'timbre' : 'instruction')
const fieldsReady = computed(() => task.value?.fields.every((key) => (
  key === 'instruction' ? draft[instructionKey.value] : draft[key]
).trim()))
const canSubmit = computed(() => !!(props.ready && (props.config?.available || props.config?.on_demand) && !submitting.value && media.value
  && (isCover.value ? reference.value : fieldsReady.value)))
const limit = computed(() => props.config?.max_seconds || (isCover.value ? 300 : 15))
const refLimit = computed(() => props.config?.reference_max_seconds || 15)
const gainSettings = computed(() => props.config?.vocal_gain_db)
const vocalGainDb = computed({
  get: () => draft.vocalGainDb ?? gainSettings.value?.default,
  set: (value) => { draft.vocalGainDb = value },
})
const gainLabel = computed(() => `${vocalGainDb.value > 0 ? '+' : ''}${vocalGainDb.value} dB`)

function submit() {
  if (!canSubmit.value) return
  if (isCover.value) {
    const vocal_gain_db = draft.sourceType === 'mix' ? vocalGainDb.value : null
    return send({ kind: 'cover', media: media.value, voice_audio: reference.value, source_type: draft.sourceType, vocal_gain_db })
  }
  const fields = Object.fromEntries(task.value.fields.map((key) => [key, draft[key === 'instruction' ? instructionKey.value : key].trim()]))
  return send({ kind: 'audio_edit', media: media.value, edit_task: draft.task, ...fields })
}

async function reuse(job, { withSeed = true } = {}) {
  error.value = ''
  media.value = reference.value = null
  seed.value = withSeed ? String(job.seed) : ''
  const options = job.audio_options || {}
  if (isCover.value) {
    draft.sourceType = options.source_type || 'mix'
    draft.vocalGainDb = draft.sourceType === 'mix' ? (options.vocal_gain_db ?? 0) : null
  }
  else {
    draft.task = options.edit_task || 'lyrics'
    draft.original = options.original || ''
    draft.replacement = options.replacement || ''
    draft[instructionKey.value] = options.instruction || ''
  }
  try {
    const [source, voice] = await Promise.all([
      fileFrom(job.input_media_url, options.source_name || job.input_media),
      job.reference_audio_url ? fileFrom(job.reference_audio_url, options.reference_name || 'reference.wav') : null,
    ])
    media.value = source
    reference.value = voice
  } catch (e) { error.value = e.message }
}
defineExpose({ reuse })
</script>

<template>
  <form class="generation-form audio-tool" @submit.prevent="submit">
    <template v-if="isCover">
      <div class="cover-tracks composer-attachment">
        <div class="track-input">
          <span class="track-title"><PhWaveform :size="17" />原曲</span>
          <AudioUpload v-model="media" label="原曲" picker-text="将歌曲拖到这里" />
          <p class="help">最长 {{ limit / 60 }} 分钟</p>
        </div>
        <div class="track-input">
          <span class="track-title"><PhMicrophoneStage :size="17" />目标音色</span>
          <AudioUpload v-model="reference" label="目标音色录音" picker-text="将音色样本拖到这里" />
          <p class="help">2–{{ refLimit }} 秒的清晰说话或清唱录音</p>
          <TargetVoiceRecorder v-model="reference" :max-seconds="refLimit" />
        </div>
      </div>
      <div class="field audio-choice composer-attachment">
        <span class="field-label" id="cover-source-type">原曲类型</span>
        <div class="pills" role="group" aria-labelledby="cover-source-type">
          <button v-for="[id, label] in [['mix', '完整歌曲'], ['vocals', '纯人声']]" :key="id" type="button"
            class="btn small" :class="{ selected: draft.sourceType === id }" :aria-pressed="draft.sourceType === id"
            @click="draft.sourceType = id">{{ label }}</button>
        </div>
      </div>
      <div v-if="draft.sourceType === 'mix' && gainSettings" class="field composer-attachment">
        <label for="cover-vocal-gain" class="field-label">人声增益 <span class="mono gain-value">{{ gainLabel }}</span></label>
        <input id="cover-vocal-gain" v-model.number="vocalGainDb" class="range" type="range"
          :min="gainSettings.min" :max="gainSettings.max" step="0.5" :aria-valuetext="gainLabel" />
      </div>
    </template>
    <template v-else>
      <div class="field audio-choice composer-attachment">
        <label class="field-label" for="auk-task">编辑</label>
        <select id="auk-task" v-model="draft.task" class="input">
          <option v-for="(item, id) in tasks" :key="id" :value="id">{{ editLabels[id]?.[0] || item.label }}</option>
        </select>
      </div>
      <div class="field composer-attachment">
        <span class="track-title"><PhWaveform :size="17" />{{ editLabels[draft.task]?.[1] || task?.input || '源音频' }}</span>
        <AudioUpload v-model="media" label="AuK 源音频" picker-text="将音频片段拖到这里" />
        <p class="help">最长 {{ limit }} 秒。 {{ draft.task === 'lyrics' ? '请使用无伴奏的清唱。' : '输出沿用原音频时长。' }}</p>
      </div>
      <div v-if="task?.fields.includes('original')" class="lyric-edit composer-attachment">
        <label class="field">原歌词<input v-model="draft.original" class="input" maxlength="1000" placeholder="要替换的歌词" /></label>
        <label class="field">新歌词<input v-model="draft.replacement" class="input" maxlength="1000" placeholder="替换后的歌词" /></label>
      </div>
      <label v-else-if="task?.fields.includes('instruction')" class="field composer-attachment">
        {{ draft.task === 'timbre' ? '目标音色' : '编辑指令' }}
        <textarea v-model="draft[instructionKey]" rows="3" class="textarea" maxlength="1000"
          :placeholder="draft.task === 'timbre' ? '低沉、平静的声音' : '描述希望如何修改音频'" />
      </label>
    </template>
    <FormFooter v-model:seed="seed" :seed-visible="false" :ready="ready" :submitting="submitting"
      :can-submit="canSubmit" :error="error" :label="isCover ? '生成翻唱' : '应用编辑'">
      <span v-if="isCover">{{ draft.sourceType === 'mix' ? '立体声混音' : '转换后的人声' }} · WAV</span>
      <span v-else>编辑后音频 · WAV</span>
    </FormFooter>
    <p v-if="config && !config.available && !config.on_demand" class="help composer-attachment" role="status">此功能需要在 Studio 服务器安装对应模型。</p>
  </form>
</template>

<style scoped>
.cover-tracks, .lyric-edit { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.track-input { min-width: 0; display: grid; align-content: start; gap: 8px; }
.track-title { display: inline-flex; align-items: center; gap: 7px; font-weight: 600; font-size: 13px; }
.track-title svg { color: var(--accent); flex-shrink: 0; }
.audio-choice { align-items: start; }
.audio-choice select { width: 100%; }
.gain-value { color: var(--accent); }
.cover-tracks .help { margin: 0; }
.lyric-edit > label { min-width: 0; font-size: 13px; }
@media (max-width: 400px) {
  .cover-tracks, .lyric-edit { grid-template-columns: minmax(0, 1fr); }
}
</style>
