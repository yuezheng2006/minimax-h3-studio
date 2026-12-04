<script setup>
import { computed, onMounted, ref } from 'vue'
import { PhArrowClockwise, PhArrowRight, PhDatabase, PhHardDrives } from '@phosphor-icons/vue'
import { api } from '../api'

const emit = defineEmits(['navigate'])
const environment = ref(null)
const error = ref('')
const loading = ref(false)
const storage = computed(() => environment.value?.storage ?? [])
const studio = computed(() => storage.value.filter(({ id }) => id === 'data' || id === 'sqlite'))
const models = computed(() => storage.value.filter(({ id }) => id !== 'data' && id !== 'sqlite'))
const sections = computed(() => [
  { id: 'studio-storage', title: 'Studio 数据', icon: PhDatabase, entries: studio.value },
  { id: 'model-storage', title: '模型目录', icon: PhHardDrives, entries: models.value },
])

async function refresh() {
  loading.value = true
  error.value = ''
  try {
    environment.value = await api.environment()
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

function sizeLabel(entry) {
  const parts = []
  if (entry.size != null) parts.push(`${(entry.size / 1024 ** 2).toFixed(1)} MiB 已使用`)
  if (entry.free != null) parts.push(`${(entry.free / 1024 ** 3).toFixed(1)} GiB 可用`)
  return parts.join(' · ')
}

onMounted(refresh)
</script>

<template>
  <section class="environment" aria-labelledby="environment-title">
    <header class="heading">
      <div>
        <h1 id="environment-title">运行环境</h1>
        <p v-if="environment?.backend === 'cloud'">云端模型 · {{ environment.cloud_model }}</p>
        <p v-else>容器内的存储路径由 Docker 挂载配置。</p>
      </div>
      <button type="button" class="btn small" :disabled="loading" @click="refresh">
        <PhArrowClockwise :size="15" /> {{ loading ? '正在检查…' : '刷新' }}
      </button>
    </header>

    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="!environment && loading" class="muted" role="status">正在检查存储…</p>
    <template v-if="environment">
      <div v-if="environment.issue" class="notice" role="alert">{{ environment.issue }}</div>
      <div v-if="environment.tls_error" class="notice" role="alert">
        HTTPS 不可用。请检查端口和数据目录中的 TLS 文件。
      </div>

      <div class="storage-grid">
        <section v-for="section in sections" :key="section.id" class="panel" :aria-labelledby="section.id">
          <h2 :id="section.id"><component :is="section.icon" :size="18" /> {{ section.title }}</h2>
          <dl>
            <div v-for="entry in section.entries" :key="entry.id" class="storage-row">
              <dt>{{ entry.label }}</dt>
              <dd class="state" :class="{ missing: !entry.exists }">
                {{ !entry.exists ? '缺失' : entry.writable ? '可写' : '只读' }}
              </dd>
              <dd class="path mono">{{ entry.path }}</dd>
              <dd v-if="sizeLabel(entry)" class="size">{{ sizeLabel(entry) }}</dd>
            </div>
          </dl>
          <a v-if="section.id === 'model-storage' && !environment.setup_required" class="model-link"
            href="/models" @click="emit('navigate', $event)">
            管理模型下载 <PhArrowRight :size="14" />
          </a>
        </section>
      </div>
    </template>
  </section>
</template>

<style scoped>
.environment { width: 100%; max-width: 1080px; }
.heading { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin: 4px 0 18px; }
h1 { margin: 0 0 7px; font-size: clamp(24px, 4vw, 34px); letter-spacing: -.045em; }
.heading p, .muted { color: var(--muted); font-size: 12px; margin: 4px 0; }
.heading button { flex-shrink: 0; }
.notice { margin: 0 0 15px; padding: 11px 14px; background: var(--accent-soft); border-radius: 10px; font-size: 13px; }
.storage-grid { display: grid; grid-template-columns: minmax(0, .85fr) minmax(0, 1.15fr); gap: 15px; align-items: start; }
.panel { padding: 15px 17px; background: var(--surface); border: 1px solid var(--line); border-radius: 12px; }
h2 { display: flex; align-items: center; gap: 9px; margin: 0 0 12px; font-size: 14px; }
h2 :deep(svg) { color: var(--accent); }
dl, dd { margin: 0; }
.storage-row { border-top: 1px solid var(--line); padding: 10px 0; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 12px; font-size: 12px; }
dt { font-weight: 600; }
.path, .size { grid-column: 1 / -1; min-width: 0; overflow-wrap: anywhere; }
.path { font-size: 12px; }
.size, .state { color: var(--muted); font-size: 11px; }
.state.missing { color: var(--live); }
.model-link { display: inline-flex; align-items: center; gap: 6px; margin-top: 6px; color: var(--accent); font-size: 12px; }
@media (max-width: 760px) { .storage-grid { grid-template-columns: minmax(0, 1fr); } }
</style>
