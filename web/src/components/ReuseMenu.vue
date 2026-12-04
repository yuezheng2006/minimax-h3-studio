<script setup>
import { nextTick, onBeforeUnmount, ref } from 'vue'
import { PhArrowCounterClockwise } from '@phosphor-icons/vue'

defineProps({ seed: [Number, String] })
const emit = defineEmits(['select'])

const button = ref(null)
const panel = ref(null)
const open = ref(false)
const position = ref({})

function close() {
  open.value = false
  document.removeEventListener('pointerdown', outside)
  document.removeEventListener('keydown', escape)
  window.removeEventListener('scroll', close, true)
  window.removeEventListener('resize', close)
}

function outside(event) {
  if (!button.value?.contains(event.target) && !panel.value?.contains(event.target)) close()
}

function escape(event) {
  if (event.key === 'Escape') {
    close()
    button.value?.focus({ preventScroll: true })
  }
}

async function toggle() {
  if (open.value) { close(); return }
  position.value = { visibility: 'hidden' }
  open.value = true
  await nextTick()
  if (!open.value || !button.value || !panel.value) return
  const anchor = button.value.getBoundingClientRect()
  const size = panel.value.getBoundingClientRect()
  position.value = {
    left: `${Math.max(12, Math.min(anchor.right - size.width, window.innerWidth - size.width - 12))}px`,
    top: `${anchor.top > size.height + 12 ? anchor.top - size.height - 6 : anchor.bottom + 6}px`,
    visibility: 'visible',
  }
  panel.value.querySelector('button')?.focus({ preventScroll: true })
  document.addEventListener('pointerdown', outside)
  document.addEventListener('keydown', escape)
  window.addEventListener('scroll', close, true)
  window.addEventListener('resize', close)
}

function pick(withSeed) {
  close()
  emit('select', withSeed)
}

onBeforeUnmount(close)
</script>

<template>
  <div class="reuse">
    <button ref="button" type="button" class="btn small" :aria-expanded="open" @click="toggle">
      <PhArrowCounterClockwise :size="14" />复用
    </button>
    <Teleport to="body">
      <div v-if="open" ref="panel" class="reuse-menu" role="group" aria-label="复用选项" :style="position">
        <button type="button" class="btn small" @click="pick(false)">不复用种子</button>
        <button
          type="button"
          class="btn small"
          :title="seed != null ? `Keep seed ${seed}` : undefined"
          @click="pick(true)"
        >
          With seed
        </button>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.small { padding: 4px 11px; font-size: 12px; }
.reuse-menu {
  position: fixed;
  z-index: 30;
  visibility: hidden;
  max-width: calc(100vw - 24px);
  display: flex;
  gap: 6px;
  padding: 8px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 10px;
  box-shadow: var(--shadow);
}
</style>
