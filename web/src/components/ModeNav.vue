<script setup>
import { PhDatabase, PhGearSix, PhPlusCircle } from '@phosphor-icons/vue'
import { computed } from 'vue'
import { generationModes } from '../generationModes'
defineProps({ models: Boolean, environment: Boolean, setupRequired: Boolean })
const emit = defineEmits(['navigate'])
const mode = defineModel({ default: 't2v' })
const groups = computed(() => [...new Set(generationModes.map((m) => m.group))].map((name) => ({ name, items: generationModes.filter((m) => m.group === name) })))
</script>
<template>
  <nav class="mode-nav" aria-label="工作台">
    <div class="pages">
      <a href="/" title="创作" :class="{ active: !models && !environment }" :aria-current="!models && !environment ? 'page' : undefined" @click="emit('navigate', $event)">
        <PhPlusCircle :size="19" />
        <span>创作</span>
      </a>
      <a href="/models" title="模型" :class="{ active: models }" :aria-current="models ? 'page' : undefined" @click="emit('navigate', $event)">
        <PhDatabase :size="19" />
        <span>模型</span>
      </a>
      <a href="/environment" title="运行环境" aria-label="运行环境" :class="{ active: environment }"
        :aria-current="environment ? 'page' : undefined" @click="emit('navigate', $event)">
        <PhGearSix :size="19" />
        <span class="desktop-environment">运行环境</span>
        <span class="mobile-environment">环境</span>
      </a>
    </div>
    <template v-if="!models && !environment && !setupRequired">
    <div v-for="group in groups" :key="group.name" class="nav-group">
      <span class="group-name mono">{{ group.name }}</span>
      <button v-for="item in group.items" :key="item.id" type="button" :aria-label="item.label" :title="item.label" :class="{ active: mode === item.id }" :aria-current="mode === item.id ? 'page' : null" @click="mode = item.id">
        <component :is="item.icon" :size="19" :weight="mode === item.id ? 'duotone' : 'regular'" />
        <span class="nav-label">{{ item.label }}<small v-if="item.hint">{{ item.hint }}</small></span>
        <small v-if="item.short" class="mobile-label mono">{{ item.short }}</small>
      </button>
    </div>
    </template>
  </nav>
</template>
<style scoped>
.mode-nav {
  --nav-gap: 28px;
  position: sticky; top: calc(var(--header-height) + var(--nav-gap));
  display: flex; flex-direction: column; gap: 23px; padding: 8px 0;
  max-height: calc(100dvh - var(--header-height) - var(--nav-gap) - var(--safe-bottom) - 24px);
  overflow-y: auto;
}
.pages { display: grid; gap: 4px; border-bottom: 1px solid var(--line); padding-bottom: 12px; }
.mobile-environment { display: none; }
.pages a { text-decoration: none; font-weight: 600; }
.nav-group { display: flex; flex-direction: column; gap: 4px; }
.group-name { color: var(--muted); font-size: 9px; letter-spacing: .12em; margin: 0 12px 5px; }
button, .pages a { display: flex; align-items: center; gap: 9px; width: 100%; border: 0; border-radius: 8px; padding: 10px 12px; background: transparent; color: var(--text-2); text-align: left; font-size: 12px; cursor: pointer; }
button:hover, .pages a:hover { background: var(--surface-sunk); color: var(--text); }
button.active, .pages a.active { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
.nav-label { min-width: 0; }
.nav-label small { display: block; font-size: 9px; color: var(--muted); font-weight: 400; margin-top: 2px; }
.mobile-label { display: none; }
button svg, .pages svg { flex-shrink: 0; }
@media (max-width: 700px) {
  .mode-nav { --nav-gap: 16px; gap: 20px; }
  .group-name, button span { display: none; }
  button, .pages a { justify-content: center; flex-direction: column; gap: 3px; padding: 9px 6px; }
  .pages a span { font-size: 8px; }
  .desktop-environment { display: none; }
  .mobile-environment { display: inline; }
  .mobile-label { display: block; font-size: 8px; }
}
</style>
