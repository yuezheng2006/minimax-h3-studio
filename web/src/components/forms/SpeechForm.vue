<script setup>
import { computed, ref, toRefs } from 'vue'
import { useDraft, useJobSubmission, fileFrom } from '../../composables/useGeneration'
import AudioUpload from '../AudioUpload.vue'
import SavedPromptBar from '../SavedPromptBar.vue'
import VoiceInputButton from '../VoiceInputButton.vue'
import FormFooter from './FormFooter.vue'
const props = defineProps({ speech: Object, audioModel: String, ready: Boolean })
const emit = defineEmits(['created'])
const choice = computed(() => props.speech?.models?.find((m) => m.id === props.audioModel))
const draft = useDraft(`speech.${props.audioModel}`, { text: '', speechMode: 'generate', instruction: '', language: 'auto', voice: 'Vivian', referenceText: '', omniAttributes: {} })
const { text, speechMode, instruction, language, voice, referenceText, omniAttributes } = toRefs(draft)
const reference = ref(null)
const { seed, submitting, error, send } = useJobSubmission(emit)
const modes = { generate: '生成', clone: '克隆声音', design: '声音设计' }
const effectiveInstruction = computed(() => props.audioModel === 'qwen3_tts' && speechMode.value === 'clone' ? '' : props.audioModel === 'omnivoice' ? Object.values(omniAttributes.value).filter(Boolean).join(', ') : instruction.value)
const canSubmit = computed(() => props.ready && !submitting.value && text.value.trim() && (speechMode.value !== 'clone' || reference.value) && (speechMode.value !== 'design' || effectiveInstruction.value.trim()))
function submit() {
  if (!canSubmit.value) return
  const body = new FormData()
  Object.entries({ kind: 'speech', audio_model: props.audioModel, prompt: text.value, speech_mode: speechMode.value, instruction: effectiveInstruction.value, language: language.value, voice: voice.value, reference_text: referenceText.value }).forEach(([k, v]) => body.append(k, v))
  if (speechMode.value === 'clone') body.append('voice_audio', reference.value)
  return send(body)
}
async function reuse(job, { withSeed = true } = {}) {
  const o = job.audio_options || {}
  text.value = job.prompt; speechMode.value = o.speech_mode || 'generate'; instruction.value = o.instruction || ''; language.value = o.language || 'auto'; voice.value = o.voice || 'Vivian'; referenceText.value = o.reference_text || ''; seed.value = withSeed && job.seed != null ? String(job.seed) : ''
  if (props.audioModel === 'omnivoice') { const parts = (o.instruction || '').split(',').map((s) => s.trim()); omniAttributes.value = Object.fromEntries((props.speech?.instruction_groups || []).map((g) => [g.id, g.values.find((v) => parts.includes(v)) || undefined])) }
  try { reference.value = job.input_media_url ? await fileFrom(job.input_media_url, job.input_media) : null } catch (e) { error.value = e.message }
}
async function useAsVoice(job) {
  try { reference.value = await fileFrom(job.audio_url, job.audio); speechMode.value = 'clone'; referenceText.value = job.prompt; text.value = ''; error.value = '' } catch (e) { error.value = e.message }
}
defineExpose({ reuse, useAsVoice })
</script>
<template>
  <form class="generation-form" @submit.prevent="submit">
    <div class="field"><span class="field-label">任务</span><div class="chips"><button v-for="m in choice?.modes || []" :key="m" type="button" class="chip" :class="{ on: speechMode === m }" :aria-pressed="speechMode === m" @click="speechMode = m">{{ modes[m] }}</button></div></div>
    <div v-if="speechMode === 'clone'" class="field composer-attachment">
      <span class="field-label">参考声音<span class="aside">最长 30 秒</span></span>
      <AudioUpload v-model="reference" label="参考声音文件" />
      <div class="field-head composer-detail">
        <label for="voice-reference-text" class="field-label">参考录音文稿<span class="aside">可选</span></label>
        <VoiceInputButton
          :id="`speech-${audioModel}-ref-text`"
          label="参考录音文稿"
          compact
          @result="(t) => { referenceText = t }"
        />
      </div>
      <textarea id="voice-reference-text" v-model="referenceText" class="textarea composer-detail" rows="3" placeholder="输入参考录音中的原话" />
      <p class="help">请使用背景噪音较少的单人清晰录音。<template v-if="audioModel === 'qwen3_tts'">若不提供文稿，Qwen 仅使用说话人特征。</template></p>
    </div>
    <div v-if="audioModel !== 'qwen3_tts' || speechMode !== 'clone'" class="field" :class="{ 'composer-attachment': speechMode === 'design' }">
      <div class="field-head">
        <label for="speech-instruction" class="field-label">{{ speechMode === 'design' ? '描述声音' : '表达方式或风格' }}<span v-if="speechMode !== 'design'" class="aside">可选</span></label>
        <VoiceInputButton
          v-if="audioModel !== 'omnivoice'"
          :id="`speech-${audioModel}-instruction`"
          :label="speechMode === 'design' ? '描述声音' : '表达方式或风格'"
          compact
          @result="(t) => { instruction = t }"
        />
      </div>
      <div v-if="audioModel === 'omnivoice'" class="voice-attributes"><label v-for="group in speech?.instruction_groups || []" :key="group.id" class="field-label">{{ group.label }}<select v-model="omniAttributes[group.id]" class="input"><option :value="undefined">自动</option><option v-for="v in group.values" :key="v" :value="v">{{ v }}</option></select></label></div>
      <textarea v-else id="speech-instruction" v-model="instruction" class="textarea" rows="3" placeholder="温暖的成年女声，普通话清晰，语速舒缓，带自然笑意。" />
      <p v-if="audioModel === 'voxcpm2'" class="help">音色描述会作为 VoxCPM2 的风格提示。</p>
    </div>
    <div v-if="speechMode === 'generate' && choice?.voices?.length" class="field"><label for="speech-voice" class="field-label">声音预设</label><select id="speech-voice" v-model="voice" class="input"><option v-for="v in choice.voices" :key="v" :value="v">{{ v }}</option></select></div>
    <div class="field composer-primary">
      <div class="field-head">
        <label for="speech-text" class="field-label">朗读文本<span class="aside mono">{{ text.length }}/4000</span></label>
        <VoiceInputButton
          :id="`speech-${audioModel}-text`"
          label="朗读文本"
          @result="(t) => { text = t }"
        />
      </div>
      <SavedPromptBar category="speech" @pick="(item) => { text = item.prompt }" />
      <textarea id="speech-text" v-model="text" class="textarea" rows="8" maxlength="4000" data-composer-prompt enterkeyhint="send" placeholder="春风轻轻吹过，樱花在空中飞舞。祝你今天愉快。" />
    </div>
    <div v-if="choice?.language" class="field"><label for="speech-language" class="field-label">语言</label><template v-if="audioModel === 'omnivoice'"><input id="speech-language" v-model="language" class="input" list="speech-languages" placeholder="自动识别、ISO 代码或语言名称" /><datalist id="speech-languages"><option v-for="(label, id) in speech?.languages" :key="id" :value="id">{{ label }}</option></datalist></template><select v-else id="speech-language" v-model="language" class="input"><option v-for="(label, id) in speech?.languages" :key="id" :value="id">{{ label }}</option></select></div>
    <p class="help">{{ choice?.label }} · audio.cpp · CUDA · WAV output</p>
    <FormFooter v-model:seed="seed" :ready="ready" :submitting="submitting" :can-submit="!!canSubmit" :error="error" :label="speechMode === 'clone' ? '生成克隆语音' : speechMode === 'design' ? '生成设计语音' : '生成语音'"><span>{{ modes[speechMode] }}</span><span class="muted">本地 CUDA 运行时</span></FormFooter>
  </form>
</template>

<style scoped>
.voice-attributes { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.voice-attributes label { flex-direction: column; align-items: stretch; gap: 6px; font-size: 12px; }
.voice-attributes select { width: 100%; }
</style>
