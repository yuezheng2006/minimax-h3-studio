<script setup>
import { inject } from 'vue'
import { modelRequirement, navigateToModels } from '../../api'
import { PhArrowUp, PhShuffle } from '@phosphor-icons/vue'
import { voiceInputActive } from '../../composables/useVoiceInput'
const openModels = inject(navigateToModels)
const seed = defineModel('seed', { default: '' })
defineProps({ ready: Boolean, submitting: Boolean, canSubmit: Boolean, error: String, label: String, seedVisible: { type: Boolean, default: true } })
</script>
<template>
  <div v-if="seedVisible" class="field">
    <label for="seed" class="field-label">随机种子<span class="aside">留空则随机</span></label>
    <div class="seed">
      <input id="seed" v-model="seed" class="input mono" type="text" inputmode="numeric" placeholder="随机" />
      <button type="button" class="btn icon" aria-label="选取随机种子" @click="seed = String(Math.floor(Math.random() * 2 ** 40))"><PhShuffle :size="16" /></button>
    </div>
  </div>
  <div class="submit">
    <span class="estimate"><slot /></span>
    <button type="submit" class="btn primary go" :disabled="!canSubmit || voiceInputActive" :aria-label="submitting ? '正在提交' : label">
      <span>{{ submitting ? '正在提交' : label }}</span>
      <PhArrowUp class="send-icon" :size="18" weight="bold" />
    </button>
  </div>
  <p v-if="!ready" class="help">服务器正在加载模型，就绪后即可提交。</p>
  <p v-if="error" class="error" role="alert">
    {{ error }}
    <a v-if="error === modelRequirement?.message" :href="modelRequirement.url" @click="openModels">打开模型页</a>
  </p>
</template>
