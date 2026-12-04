<script setup>
import { computed } from 'vue'
import { PhMicrophone, PhStop, PhX } from '@phosphor-icons/vue'
import { useVoiceInput } from '../composables/useVoiceInput'

const file = defineModel({ default: null })
const props = defineProps({ maxSeconds: { type: Number, required: true } })
const secure = window.isSecureContext
const { phase, elapsed, error, disabled, start, stop, cancel } = useVoiceInput('cover-target-voice', {
  minSeconds: 2,
  maxSeconds: () => props.maxSeconds,
  onRecording: (recorded) => { file.value = recorded },
})
const timer = computed(() => `0:${String(elapsed.value).padStart(2, '0')}`)
</script>

<template>
  <div class="voice-recorder">
    <div class="controls">
      <button v-if="phase === 'recording'" type="button" class="btn small recording"
        aria-label="停止录制目标音色" @click="stop">
        <PhStop :size="13" weight="fill" />
        <span>停止</span><span class="mono">{{ timer }}</span>
      </button>
      <span v-else-if="phase === 'checking'" class="help" role="status">正在开启麦克风…</span>
      <button v-else type="button" class="btn small" :disabled="!secure || disabled" @click="start">
        <PhMicrophone :size="15" />{{ file ? '重新录制' : '录制声音' }}
      </button>
      <button v-if="phase !== 'idle'" type="button" class="btn small icon" aria-label="取消录制目标音色" @click="cancel()">
        <PhX :size="14" />
      </button>
    </div>
    <p v-if="!secure" class="help">请在顶部切换到 HTTPS 后录音。</p>
    <p v-if="error" class="record-error" role="alert">{{ error }}</p>
    <p class="sample">
      <span>朗读或清唱以下示例</span>
      <span lang="zh">今天的风很轻，树叶在沙沙响。我们慢慢走回家吧。</span>
    </p>
  </div>
</template>

<style scoped>
.voice-recorder { display: grid; gap: 7px; }
.controls { display: flex; align-items: center; gap: 6px; min-height: 30px; }
.controls .btn { white-space: nowrap; }
.recording { color: var(--live); border-color: var(--live); }
.record-error { margin: 0; color: var(--live); font-size: 12px; }
.sample { display: grid; gap: 3px; margin: 0; padding-left: 9px; border-left: 2px solid var(--line); }
.sample span:first-child { color: var(--muted); font-size: 11px; }
.sample span:last-child { font-size: 12px; line-height: 1.5; }
</style>
