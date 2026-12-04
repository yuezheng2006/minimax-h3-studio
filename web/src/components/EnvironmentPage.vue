<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { PhArrowClockwise, PhArrowRight } from '@phosphor-icons/vue'
import { api } from '../api'

const emit = defineEmits(['ready', 'navigate'])
const environment = ref(null)
const draft = reactive({})
const setupKey = ref('')
const adminKey = ref('')
const keyError = ref('')
const error = ref('')
const saving = ref(false)
const waiting = ref(false)
const reconnect = ref('')
const action = ref('')
let epoch = 0
let timer
let mounted = false
const checks = computed(() => environment.value?.checks || [])
const installing = computed(() => environment.value?.installation?.status === 'installing')
const unlocked = computed(() => !!environment.value?.admin && !saving.value && !waiting.value && !installing.value)
const canInstall = computed(() => unlocked.value && environment.value?.can_install && !action.value)
const grouped = computed(() => [
  { id: 'host', label: '主机', checks: checks.value.filter((check) => check.action === 'host') },
  { label: '核心运行时', checks: checks.value.filter((check) => check.action === 'core'), action: 'core', button: '安装核心运行时' },
  { label: '附加组件', checks: checks.value.filter((check) => ['turbo', 'kitchen'].includes(check.action)) },
])
const states = {
  unknown: '待检查', ready: '就绪', missing: '缺失', disabled: '已禁用',
  unavailable: '不可用', installing: '安装中', downloading: '下载中',
  queued: '排队中', paused: '已暂停', pausing: '正在暂停', failed: '失败',
}
const mainFields = [
  ['data', 'Studio 数据目录'],
  ['comfyui', 'ComfyUI 目录'],
]
const advancedFields = [
  ['python', 'Python 可执行文件'],
  ['audio_cpp_dir', 'audio.cpp 目录'],
  ['audio_tools_dir', 'SoulX 和 AuK 目录'],
  ['pip_index', 'PyPI 镜像'],
]

async function refresh({ check = false, unlock = false } = {}) {
  clearTimeout(timer)
  const version = ++epoch
  try {
    const info = await api.environment(adminKey.value, check)
    if (!mounted || version !== epoch) return
    if (unlock) {
      keyError.value = info.admin ? '' : '配置密钥无效，请使用 HTTPS 地址。'
      if (info.admin) setupKey.value = ''
    }
    if (!environment.value || (waiting.value && !info.restarting)) Object.assign(draft, info.configuration)
    if (waiting.value && !info.restarting) {
      waiting.value = false
      emit('ready')
    }
    if (environment.value?.setup_required && !info.setup_required) emit('ready')
    environment.value = info
  } catch (err) {
    if (!environment.value && !waiting.value) error.value = err.message
  } finally {
    if (version === epoch && mounted) timer = setTimeout(refresh, waiting.value ? 900 : 1800)
  }
}

function unlock() {
  adminKey.value = setupKey.value.trim()
  refresh({ unlock: true })
}

function useManagedPaths() {
  Object.assign(draft, environment.value.managed_paths)
}

function advancedPlaceholder(key) {
  const { configuration, default_paths, managed_paths } = environment.value
  if (key === 'audio_cpp_dir' && draft.comfyui !== configuration.comfyui) {
    return draft.comfyui ? 'Next to the selected ComfyUI directory' : 'Inside the Studio data directory'
  }
  if ((key === 'audio_tools_dir' || (key === 'audio_cpp_dir' && !draft.comfyui)) && draft.data !== configuration.data) {
    return 'Inside the selected Studio data directory'
  }
  return default_paths?.[key] ?? managed_paths[key]
}

async function save() {
  saving.value = true
  error.value = ''
  try {
    const reply = await api.saveEnvironment(adminKey.value, draft)
    reconnect.value = reply.reconnect_url || ''
    waiting.value = true
    if (reconnect.value) clearTimeout(timer)
    else refresh()
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

async function install(target) {
  action.value = target
  error.value = ''
  let source = 'hf-mirror'
  try { if (localStorage.getItem('h3.hfSource') === 'huggingface') source = 'huggingface' } catch { /* storage */ }
  try {
    await api.installEnvironment(adminKey.value, target, source)
    refresh()
  } catch (err) {
    error.value = err.message
  } finally {
    action.value = ''
  }
}

function gib(value) {
  return value == null ? '—' : `${(value / 1024 ** 3).toFixed(1)} GiB free`
}

function runtimeProgress(runtime) {
  const total = runtime.files.reduce((sum, file) => sum + (file.size ?? 0), 0)
  const downloaded = runtime.files.reduce((sum, file) => sum + file.downloaded, 0)
  return runtime.files.every((file) => file.size != null) && total ? Math.min(100, downloaded / total * 100) : undefined
}

onMounted(() => { mounted = true; refresh() })
onUnmounted(() => { mounted = false; clearTimeout(timer) })
</script>

<template>
  <section class="environment" aria-labelledby="environment-title">
    <header class="heading">
      <div>
        <h1 id="environment-title">运行环境</h1>
        <p>配置服务器、检查依赖并安装所需运行时。</p>
      </div>
      <button v-if="environment" type="button" class="btn small" :disabled="environment.checking" @click="refresh({ check: true })">
        <PhArrowClockwise :size="15" /> {{ environment.checking ? '正在检查…' : '重新检查' }}
      </button>
    </header>

    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="!environment" class="muted" role="status">正在读取服务器配置…</p>
    <template v-else>
      <div v-if="waiting || environment.restarting" class="notice" role="status">
        <span>正在应用配置并重启 Studio…</span>
        <a v-if="reconnect" :href="reconnect">在新地址打开 Studio</a>
      </div>
      <div v-else-if="environment.setup_required" class="notice" role="status">
        <strong>需要配置</strong>
        <span>{{ environment.issue }}</span>
      </div>
      <div v-if="environment.tls_error" class="notice" role="status">
        <strong>HTTPS</strong><span>{{ environment.tls_error }}</span>
      </div>

      <div class="environment-layout">
        <div class="settings-column">
          <section class="panel" aria-labelledby="configuration-title">
            <h2 id="configuration-title">配置</h2>
            <form v-if="!environment.admin" class="unlock" @submit.prevent="unlock">
              <label class="field-label" for="setup-key">配置密钥</label>
              <div class="inline-field">
                <input id="setup-key" v-model="setupKey" class="input" type="password" autocomplete="off" />
                <button type="submit" class="btn small" :disabled="!setupKey.trim()">解锁</button>
              </div>
              <p class="muted">远程修改时请使用 HTTPS，并在 GPU 主机上获取密钥。</p>
              <code class="mono key-command">python3 server/environment_config.py --setup-key</code>
              <p v-if="keyError" class="error" role="alert">{{ keyError }}</p>
            </form>
            <form class="configuration" @submit.prevent="save">
              <fieldset :disabled="!unlocked">
                <label v-for="[key, label] in mainFields" :key="key">
                  <span class="field-label">{{ label }}</span>
                  <input v-model.trim="draft[key]" class="input mono" type="text" :placeholder="environment.managed_paths[key]" required />
                </label>
                <button type="button" class="btn small" @click="useManagedPaths">使用托管的 ComfyUI 和 Python</button>
                <details>
                  <summary>高级设置</summary>
                  <div class="advanced">
                    <label v-for="[key, label] in advancedFields" :key="key">
                      <span class="field-label">{{ label }}</span>
                      <input v-model.trim="draft[key]" class="input mono" type="text" :placeholder="advancedPlaceholder(key)"
                        :aria-label="label" :aria-describedby="['audio_cpp_dir', 'audio_tools_dir'].includes(key) ? `hint-${key}` : undefined" />
                      <small v-if="key === 'audio_cpp_dir'" id="hint-audio_cpp_dir" class="muted">
                        留空则使用{{ draft.comfyui ? '与 ComfyUI 同级' : 'Studio 数据目录下' }}的 audio.cpp 文件夹。
                      </small>
                      <small v-if="key === 'audio_tools_dir'" id="hint-audio_tools_dir" class="muted">
                        留空则使用 Studio 数据目录下的 audio_tools 文件夹。
                      </small>
                    </label>
                    <label class="checkbox"><input v-model="draft.https_enabled" type="checkbox" /> 启用 HTTPS</label>
                    <label v-if="draft.https_enabled">
                      <span class="field-label">HTTPS 端口</span>
                      <input v-model.number="draft.https_port" class="input mono" type="number" min="1" max="65535" required />
                    </label>
                    <p class="muted">HTTP 端口 {{ environment.http_port }} 由启动器管理。</p>
                  </div>
                </details>
                <button type="submit" class="btn primary">{{ saving ? '正在保存…' : '保存并重启' }}</button>
              </fieldset>
            </form>
          </section>

          <section class="panel" aria-labelledby="storage-title">
            <h2 id="storage-title">存储</h2>
            <dl class="storage">
              <div v-for="disk in environment.storage" :key="disk.id" class="check-row">
                <dt>{{ disk.label }}</dt>
                <dd class="muted">{{ disk.writable ? gib(disk.free) : disk.path ? '需要写入权限' : '未配置' }}</dd>
                <dd v-if="disk.path" class="detail mono">{{ disk.path }}</dd>
              </div>
            </dl>
          </section>
        </div>

        <div class="diagnostics-column">
          <section v-for="group in grouped" :key="group.label" class="panel">
            <h2>{{ group.label }}</h2>
            <p v-for="gpu in group.id === 'host' ? environment.gpu : []" :key="gpu" class="gpu mono">{{ gpu }}</p>
            <div v-for="check in group.checks" :key="check.id" class="check-row">
              <span>{{ check.label }}</span>
              <span class="state" :class="check.status">{{ states[check.status] || check.status }}</span>
              <span v-if="check.detail" class="detail">{{ check.detail }}</span>
              <button v-if="check.action === 'turbo' && check.status === 'missing'" type="button" class="btn small"
                :disabled="!canInstall" @click="install('turbo')">安装节点</button>
              <button v-if="check.action === 'kitchen' && check.status === 'missing'" type="button" class="btn small"
                :disabled="!canInstall || environment.setup_required" @click="install('kitchen')">构建 CUDA 后端</button>
            </div>
            <p v-if="group.id === 'host' && group.checks.some(check => check.status === 'missing')" class="muted">
              系统依赖和 NVIDIA 驱动安装在 GPU 主机上。
            </p>
            <button v-if="group.action && (environment.setup_required || group.checks.some(check => check.status === 'missing'))"
              type="button" class="btn primary small" :disabled="!canInstall || !environment.configuration.comfyui" @click="install(group.action)">
              {{ action === group.action ? '正在启动…' : group.button }}
            </button>
            <p v-if="group.action && environment.diagnostics_error" class="error">{{ environment.diagnostics_error }}</p>
            <p v-if="group.action && !environment.can_install" class="muted">自动安装需要 Linux x86-64 GPU 主机。</p>
          </section>

          <section class="panel" aria-labelledby="runtimes-title">
            <h2 id="runtimes-title">功能运行时</h2>
            <div v-for="runtime in environment.runtimes" :key="runtime.id" class="check-row">
              <span>{{ runtime.label }}</span>
              <span class="state" :class="runtime.status">
                {{ runtime.id === 'audio-cpp-runtime' && runtime.status === 'ready'
                  ? environment.audio_runtime_running ? '运行中' : '已安装 · 空闲'
                  : states[runtime.status] || runtime.status }}
              </span>
              <code v-if="runtime.path" class="detail mono">{{ runtime.path }}</code>
              <span v-if="runtime.message" class="detail">{{ runtime.message }}</span>
              <progress v-if="['downloading', 'queued'].includes(runtime.status)" class="detail"
                :value="runtimeProgress(runtime)" max="100" :aria-label="`${runtime.label} 安装进度`" />
              <button v-if="['missing', 'failed', 'paused'].includes(runtime.status)" type="button" class="btn small"
                :disabled="!canInstall" @click="install(runtime.id)">{{ runtime.status === 'failed' ? '重试' : '安装' }}</button>
            </div>
            <div class="check-row"><span>FFmpeg</span><span class="state">{{ environment.ffmpeg ? '就绪' : '缺失' }}</span></div>
            <a v-if="!environment.setup_required" class="model-link" href="/models" @click="emit('navigate', $event)">
              管理模型下载 <PhArrowRight :size="14" />
            </a>
          </section>
        </div>
      </div>
      <section v-if="environment.installation" class="panel install-log" aria-labelledby="installation-title">
        <h2 id="installation-title">安装</h2>
        <p role="status">{{ states[environment.installation.status] }}<template v-if="environment.installation.message"> · {{ environment.installation.message }}</template></p>
        <details v-if="environment.log?.length" open>
          <summary>安装日志</summary>
          <pre class="mono">{{ environment.log.join('\n') }}</pre>
        </details>
      </section>
    </template>
  </section>
</template>

<style scoped>
.environment { max-width: 1150px; width: 100%; }
.heading { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin: 4px 0 18px; }
h1 { margin: 0 0 7px; font-size: clamp(24px, 4vw, 34px); letter-spacing: -.045em; }
.heading p, .muted { color: var(--muted); font-size: 12px; margin: 4px 0; }
.heading button { flex-shrink: 0; }
.notice { display: grid; gap: 5px; margin-bottom: 15px; padding: 11px 14px; background: var(--accent-soft); border-radius: 10px; font-size: 13px; overflow-wrap: anywhere; }
.environment-layout { display: grid; grid-template-columns: minmax(0, .95fr) minmax(0, 1.05fr); gap: 15px; align-items: start; }
.panel { margin: 0 0 12px; padding: 13px 15px; background: var(--surface); border: 1px solid var(--line); border-radius: 12px; }
h2 { margin: 0 0 12px; font-size: 14px; }
fieldset { display: grid; gap: 12px; padding: 0; border: none; min-width: 0; margin: 0; }
fieldset button, .check-row button { justify-self: start; }
input:not([type=checkbox]) { width: 100%; font-size: 12px; }
.advanced { display: grid; gap: 10px; margin-top: 10px; }
.checkbox { display: flex; align-items: center; gap: 8px; font-size: 12px; }
summary { cursor: pointer; font-size: 12px; }
.inline-field { display: flex; align-items: center; gap: 8px; }
.unlock { padding-bottom: 12px; margin-bottom: 13px; border-bottom: 1px solid var(--line); }
.key-command { font-size: 10px; overflow-wrap: anywhere; }
.storage { margin: 0; }
.storage dd { margin: 0; }
.check-row { border-top: 1px solid var(--line); padding: 8px 0; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 8px; font-size: 12px; }
.state { color: var(--muted); text-align: right; font-size: 11px; }
.state.ready { color: var(--text); font-weight: 600; }
.state.missing, .state.failed { color: var(--live); }
.detail { grid-column: 1 / -1; font-size: 11px; color: var(--muted); min-width: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.gpu { font-size: 11px; overflow-wrap: anywhere; }
progress { width: 100%; accent-color: var(--accent); }
pre { max-height: 240px; overflow: auto; font-size: 11px; white-space: pre-wrap; overflow-wrap: anywhere; }
.install-log { margin-top: 2px; }
.install-log p { margin: 0 0 9px; font-size: 12px; }
.model-link { display: inline-flex; align-items: center; gap: 6px; color: var(--accent); font-size: 12px; }
@media (max-width: 1050px) { .environment-layout { grid-template-columns: 1fr; gap: 0; } }
@media (max-width: 700px) {
  .panel { padding-inline: 10px; }
  .heading { flex-wrap: wrap; }
}
</style>
