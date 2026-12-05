<script setup>
import { onBeforeUnmount, ref } from 'vue'
import { PhBookmarkSimple, PhTrash } from '@phosphor-icons/vue'
import { useSavedPrompts } from '../composables/useSavedPrompts'

const props = defineProps({
  category: { type: String, required: true },
})
const emit = defineEmits(['pick'])

const { listFor, removePrompt } = useSavedPrompts()
const items = listFor(props.category)

const deleteDialog = ref(null)
const pendingDelete = ref(null)

let pressTimer = 0
let longPressed = false
let startX = 0
let startY = 0

function clearPress() {
  clearTimeout(pressTimer)
  pressTimer = 0
}

function askDelete(item) {
  pendingDelete.value = item
  deleteDialog.value?.showModal()
}

function onPointerDown(item, event) {
  if (event.button && event.button !== 0) return
  longPressed = false
  startX = event.clientX
  startY = event.clientY
  clearPress()
  pressTimer = setTimeout(() => {
    longPressed = true
    pressTimer = 0
    navigator.vibrate?.(10)
    askDelete(item)
  }, 550)
}

function onPointerMove(event) {
  if (!pressTimer) return
  if (Math.hypot(event.clientX - startX, event.clientY - startY) > 8) {
    clearPress()
  }
}

function onPointerEnd() {
  clearPress()
}

function onClick(item) {
  if (longPressed) {
    longPressed = false
    return
  }
  emit('pick', item)
}

function closeDelete() {
  deleteDialog.value?.close()
  pendingDelete.value = null
}

function confirmDelete() {
  if (pendingDelete.value) removePrompt(pendingDelete.value.id)
  closeDelete()
}

onBeforeUnmount(clearPress)
</script>

<template>
  <div v-if="items.length" class="saved-bar" role="list" aria-label="已保存的提示词">
    <button
      v-for="item in items"
      :key="item.id"
      type="button"
      class="saved-chip"
      role="listitem"
      :title="`${item.name} — tap to fill, long-press to delete`"
      @pointerdown="onPointerDown(item, $event)"
      @pointermove="onPointerMove"
      @pointerup="onPointerEnd"
      @pointercancel="onPointerEnd"
      @pointerleave="onPointerEnd"
      @contextmenu.prevent="askDelete(item)"
      @click="onClick(item)"
    >
      <PhBookmarkSimple :size="12" weight="fill" />
      <span>{{ item.name }}</span>
    </button>
  </div>

  <dialog ref="deleteDialog" class="confirm-dialog" aria-labelledby="del-saved-title" @click.self="closeDelete">
    <div v-if="pendingDelete" class="confirm-body">
      <h3 id="del-saved-title">删除已保存的提示词？</h3>
      <p class="confirm-name">{{ pendingDelete.name }}</p>
      <p class="confirm-preview">{{ pendingDelete.prompt }}</p>
      <div class="confirm-actions">
        <button type="button" class="btn" @click="closeDelete">取消</button>
        <button type="button" class="btn danger" @click="confirmDelete">
          <PhTrash :size="14" />删除
        </button>
      </div>
    </div>
  </dialog>
</template>

<style scoped>
.saved-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  overflow-x: auto;
  overscroll-behavior-x: contain;
  scrollbar-width: none;
  padding: 1px 0 2px;
  min-width: 0;
}
.saved-bar::-webkit-scrollbar { display: none; }

.saved-chip {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 180px;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--surface-sunk);
  color: var(--text-2);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  -webkit-touch-callout: none;
  user-select: none;
  touch-action: pan-x;
  transition: border-color .15s, color .15s, background .15s;
}
.saved-chip span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.saved-chip:hover {
  border-color: var(--accent);
  color: var(--accent);
  background: var(--accent-soft);
}
.saved-chip:active {
  transform: scale(.98);
}

.confirm-dialog {
  width: min(380px, calc(100vw - 32px));
  padding: 0;
  border: 1px solid var(--line);
  border-radius: var(--r-card);
  box-shadow: var(--shadow);
  background: var(--surface);
  color: var(--text);
}
.confirm-dialog::backdrop { background: rgb(0 0 0 / 48%); }
.confirm-body { display: grid; gap: 10px; padding: 20px; }
h3 { margin: 0; font-size: 16px; }
.confirm-name { margin: 0; font-size: 13.5px; font-weight: 600; color: var(--text); }
.confirm-preview {
  margin: 0;
  font-size: 12.5px;
  color: var(--text-2);
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
  white-space: pre-line;
}
.confirm-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px; }
</style>
