<script setup>
import { PhTextAlignLeft, PhRows } from '@phosphor-icons/vue'
import SavedPromptBar from '../SavedPromptBar.vue'
import VoiceInputButton from '../VoiceInputButton.vue'
const rawMode = defineModel('rawMode')
const raw = defineModel('raw')
const sections = defineModel('sections')
defineProps({ mode: String })
const emit = defineEmits(['toggle-raw', 'pick-prompt'])
const SECTIONS = [
  { key: 'picture', tag: 'integrated_multimodal_description', label: '画面', rows: 6,
    help: '描述风格、主体、动作、运镜和光线。对白可写为 <d>[Chinese] 你好。</d>。',
    refTag: 'detailed_description',
    refHelp: '用 <Subject 1>、<Subject 2> 指代主体，并描述动作、运镜和光线。对白可写为 <d>[Chinese] 你好。</d>。' },
  { key: 'sound', tag: 'overall_soundscape', label: '声音', rows: 2,
    help: '描述对白、环境声和音效。' },
  { key: 'score', tag: 'non_diegetic_music', label: '音乐', rows: 2,
    help: '描述背景音乐。留空则不加配乐。' },
]
const PICTURE_HINT = {
  t2v: '写实电影风格。日出时，渔夫把滴水的渔网拉到木船上……',
  i2v: '保留 <Picture 1> 的主体和场景，描述动作与运镜……',
  r2v: '写实风格，午后阳光明亮。<Subject 1> 骑着 <Subject 2> 沿巴黎街道朝镜头移动……',
}
</script>
<template>
    <div class="field composer-primary">
      <div class="field-head" :class="{ 'composer-detail': !rawMode }">
        <span class="field-label composer-detail">提示词</span>
        <button type="button" class="btn quiet small composer-detail" @click="emit('toggle-raw')">
          <component :is="rawMode ? PhRows : PhTextAlignLeft" :size="14" />
          {{ rawMode ? '分段编辑' : '原始提示词' }}
        </button>
        <VoiceInputButton
          v-if="rawMode"
          id="video-raw"
          label="原始提示词"
          @result="(t) => { raw = t }"
        />
      </div>
      <SavedPromptBar category="video" @pick="emit('pick-prompt', $event)" />

      <textarea
        v-if="rawMode"
        v-model="raw"
        class="textarea mono raw"
        rows="12"
        data-composer-prompt
        enterkeyhint="send"
        spellcheck="false"
        aria-label="原始提示词"
        placeholder="integrated_multimodal_description: ..."
      />
      <div v-else class="sections">
        <div v-for="s in SECTIONS" :key="s.key" class="section" :class="{ 'composer-detail': s.key !== 'picture' }">
          <div class="section-head">
            <label :for="`sec-${s.key}`" class="section-label">
              {{ s.label }}<span class="mono tag">{{ mode === 'r2v' && s.refTag ? s.refTag : s.tag }}</span>
            </label>
            <VoiceInputButton
              :id="`video-${s.key}`"
              :label="s.label"
              :compact="s.key !== 'picture'"
              @result="(t) => { sections[s.key] = t }"
            />
          </div>
          <textarea
            :id="`sec-${s.key}`"
            v-model="sections[s.key]"
            class="textarea"
            :rows="s.rows"
            :data-composer-prompt="s.key === 'picture' ? '' : undefined"
            :enterkeyhint="s.key === 'picture' ? 'send' : undefined"
            spellcheck="false"
            :placeholder="s.key === 'picture' ? PICTURE_HINT[mode] : ''"
          />
          <p class="help">{{ mode === 'r2v' && s.refHelp ? s.refHelp : s.help }}</p>
        </div>
      </div>
      <p v-if="mode === 'i2v'" class="help">首帧为 &lt;Picture 1&gt;，尾帧为 &lt;Picture 2&gt;。若提示词未注明，服务器会自动补齐。</p>
      <p v-if="mode === 'r2v' && !rawMode" class="help">主体定义、摘要与保留要求会根据图片生成，打开原始提示词可查看完整内容。</p>
    </div>

</template>
