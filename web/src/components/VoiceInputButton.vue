<script setup>
import { computed } from 'vue'
import { PhCircleNotch, PhMicrophone, PhMicrophoneSlash, PhStop, PhX } from '@phosphor-icons/vue'
import { useVoiceInput } from '../composables/useVoiceInput'

const props = defineProps({
  id: { type: String, required: true },
  label: { type: String, default: 'Prompt' },
  language: { type: String, default: 'auto' },
  compact: { type: Boolean, default: false },
})
const emit = defineEmits(['result'])

const {
  phase,
  elapsed,
  error,
  disabled,
  queueBusy,
  unavailableReason,
  start,
  stop,
  cancel,
  clearError,
} = useVoiceInput(props.id, {
  onResult: (text) => emit('result', text),
  language: () => props.language,
})

const timerText = computed(() => {
  const m = Math.floor(elapsed.value / 60)
  const s = String(elapsed.value % 60).padStart(2, '0')
  return `${m}:${s}`
})

const buttonTitle = computed(() => {
  if (unavailableReason.value) return unavailableReason.value
  return `Voice input for ${props.label} (Qwen3-ASR)`
})
</script>

<template>
  <span class="voice-controls" :class="{ active: phase !== 'idle', compact }">
    <template v-if="phase === 'recording'">
      <button
        type="button"
        class="btn small voice-stop"
        :aria-label="`Stop recording for ${label}`"
        title="点击停止录音并识别"
        @click="stop"
      >
        <i class="voice-dot" aria-hidden="true" />
        <span class="mono voice-time">{{ timerText }}</span>
        <PhStop :size="11" weight="fill" />
        <span>停止</span>
      </button>
      <button
        type="button"
        class="btn quiet icon small voice-cancel"
        :aria-label="`Cancel recording for ${label}`"
        title="取消录音"
        @click="cancel()"
      >
        <PhX :size="13" />
      </button>
    </template>

    <span v-else-if="phase === 'transcribing'" class="voice-busy" role="status" aria-live="polite">
      <PhCircleNotch :size="13" class="voice-spin" />
      <span>正在识别…</span>
    </span>

    <span v-else-if="phase === 'checking'" class="voice-busy" role="status" aria-live="polite">
      <PhCircleNotch :size="13" class="voice-spin" />
      <span>正在启动…</span>
    </span>

    <button
      v-else
      type="button"
      class="btn quiet small voice-trigger"
      :class="{ unavailable: disabled }"
      :disabled="disabled"
      :title="buttonTitle"
      :aria-label="buttonTitle"
      @click="start"
    >
      <component :is="queueBusy ? PhMicrophoneSlash : PhMicrophone" :size="14" />
      <span v-if="!compact">{{ queueBusy ? 'Queue busy' : 'Voice' }}</span>
    </button>
  </span>

  <p v-if="error" class="voice-error" role="alert">
    <span>{{ error }}</span>
    <button type="button" class="voice-dismiss" aria-label="关闭语音输入错误提示" @click="clearError">
      <PhX :size="12" />
    </button>
  </p>
</template>

<style scoped>
.voice-controls {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex: none;
}
.voice-trigger {
  gap: 5px;
  color: var(--text-2);
}
.voice-trigger:hover:not(:disabled) {
  color: var(--accent);
  background: var(--accent-soft);
}
.voice-trigger.unavailable {
  color: var(--muted);
}
.voice-controls.compact .voice-trigger {
  padding: 3px 6px;
}

.voice-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  animation: voice-pulse 1.1s ease-in-out infinite;
}
.voice-time {
  font-size: 11.5px;
  font-weight: 600;
}
.voice-stop {
  background: var(--live);
  border-color: var(--live);
  color: #fff;
  gap: 5px;
  padding: 3px 10px;
}
.voice-stop:hover:not(:disabled) {
  border-color: var(--live);
  filter: brightness(0.95);
}
.voice-cancel {
  padding: 4px;
  color: var(--muted);
}
.voice-busy {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--accent);
  padding: 3px 6px;
}
.voice-spin {
  animation: voice-spin 0.9s linear infinite;
}

.voice-error {
  flex: 1 0 100%;
  margin: 2px 0 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  font-weight: 400;
  color: var(--live);
  line-height: 1.4;
}
.voice-dismiss {
  flex: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 0;
  background: transparent;
  color: inherit;
  padding: 2px;
  border-radius: 999px;
  cursor: pointer;
  opacity: 0.75;
}
.voice-dismiss:hover {
  opacity: 1;
  background: var(--surface-sunk);
}

@keyframes voice-pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}
@keyframes voice-spin {
  to { transform: rotate(360deg); }
}
</style>
