<script setup>
import { nextTick, ref } from 'vue'
import { PhBookmarkSimple } from '@phosphor-icons/vue'
import { CATEGORY_LABELS, promptCategoryForMode, suggestPromptName, useSavedPrompts } from '../composables/useSavedPrompts'

const { savePrompt } = useSavedPrompts()

const dialog = ref(null)
const nameInput = ref(null)
const category = ref('video')
const name = ref('')
const promptText = ref('')
const lyrics = ref('')
const error = ref('')

function open(job) {
  const cat = promptCategoryForMode(job?.mode)
  if (!cat) return
  category.value = cat
  name.value = suggestPromptName(job.prompt)
  promptText.value = (job.prompt || '').trim()
  lyrics.value = (job.lyrics || '').trim()
  error.value = ''
  dialog.value?.showModal()
  nextTick(() => {
    nameInput.value?.focus()
    nameInput.value?.select()
  })
}

function close() {
  dialog.value?.close()
}

function submit() {
  if (!name.value.trim()) {
    error.value = 'Please enter a name.'
    nameInput.value?.focus()
    return
  }
  if (!promptText.value.trim()) {
    error.value = 'Prompt cannot be empty.'
    return
  }
  savePrompt({
    category: category.value,
    name: name.value,
    prompt: promptText.value,
    lyrics: category.value === 'music' ? lyrics.value : '',
  })
  close()
}

defineExpose({ open })
</script>

<template>
  <dialog ref="dialog" class="save-dialog" aria-labelledby="save-prompt-title" @click.self="close">
    <form class="save-form" @submit.prevent="submit">
      <div class="save-head">
        <h2 id="save-prompt-title">保存提示词</h2>
        <span class="cat-pill">{{ CATEGORY_LABELS[category] || category }}</span>
      </div>
      <label class="field">
        <span class="field-label">名称</span>
        <input
          ref="nameInput"
          v-model="name"
          class="input"
          type="text"
          maxlength="48"
          placeholder="用于快速填充的简短名称"
          @input="error = ''"
        />
      </label>
      <label class="field">
        <span class="field-label">提示词</span>
        <textarea
          v-model="promptText"
          class="textarea"
          rows="5"
          spellcheck="false"
          @input="error = ''"
        />
      </label>
      <label v-if="category === 'music' && lyrics" class="field">
        <span class="field-label">歌词</span>
        <textarea v-model="lyrics" class="textarea mono" rows="3" spellcheck="false" />
      </label>
      <p v-if="error" class="save-error" role="alert">{{ error }}</p>
      <div class="save-actions">
        <button type="button" class="btn" @click="close">取消</button>
        <button type="submit" class="btn primary">
          <PhBookmarkSimple :size="15" weight="fill" />保存
        </button>
      </div>
    </form>
  </dialog>
</template>

<style scoped>
.save-dialog {
  width: min(440px, calc(100vw - 32px));
  padding: 0;
  border: 1px solid var(--line);
  border-radius: var(--r-card);
  box-shadow: var(--shadow);
  background: var(--surface);
  color: var(--text);
}
.save-dialog::backdrop { background: rgb(0 0 0 / 48%); }
.save-form { display: grid; gap: 12px; padding: 20px; }
.save-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
h2 { margin: 0; font-size: 17px; }
.cat-pill {
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--accent);
  background: var(--accent-soft);
}
.save-error { margin: 0; font-size: 13px; color: var(--live); }
.save-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 2px; }
</style>
