<script setup>
import { computed, ref } from 'vue'
import { PhCertificate, PhDownloadSimple, PhLockSimple, PhLockSimpleOpen } from '@phosphor-icons/vue'

const props = defineProps({ transport: Object })

const dialog = ref(null)
const isHttps = typeof window !== 'undefined' && window.location.protocol === 'https:'
const enabled = computed(() => !!props.transport?.https_port)

function originFor(protocol, port) {
  if (typeof window === 'undefined' || !port) return ''
  const host = window.location.hostname
  const formattedHost = host.includes(':') ? `[${host}]` : host
  const defaultPort = protocol === 'https:' ? 443 : 80
  const portPart = Number(port) === defaultPort ? '' : `:${port}`
  return `${protocol}//${formattedHost}${portPart}${window.location.pathname}${window.location.search}${window.location.hash}`
}

const httpsUrl = computed(() => originFor('https:', props.transport?.https_port))
const httpUrl = computed(() => originFor('http:', props.transport?.http_port))
const caUrl = computed(() => props.transport?.ca_url || '/ca.crt')
</script>

<template>
  <div v-if="enabled" class="transport">
    <template v-if="!isHttps">
      <button
        type="button"
        class="btn transport-btn"
        title="安装本地根证书以信任 HTTPS"
        @click="dialog?.showModal()"
      >
        <PhCertificate :size="13" />
        <span>CA</span>
      </button>
      <a class="btn transport-btn" :href="httpsUrl" title="切换到 HTTPS">
        <PhLockSimple :size="13" />
        <span>HTTPS</span>
      </a>
    </template>
    <a v-else class="btn transport-btn" :href="httpUrl" title="切换到 HTTP">
      <PhLockSimpleOpen :size="13" />
      <span>HTTP</span>
    </a>

    <dialog ref="dialog" class="cert-dialog" aria-labelledby="cert-dialog-title" @click.self="dialog?.close()">
      <div class="cert-body">
        <h2 id="cert-dialog-title">信任本地 HTTPS 证书</h2>
        <p class="intro">
          Install this server's local Root CA once on your device so HTTPS opens without warnings and iOS enables Save to Photos for videos.
        </p>
        <ol class="steps">
          <li>在 Safari 中点击下方的<strong>下载根证书</strong>并允许下载描述文件。</li>
          <li>在 iPhone 或 iPad 上打开<strong>设置 → 已下载描述文件 → 安装</strong>。</li>
          <li>然后打开<strong>设置 → 通用 → 关于本机 → 证书信任设置</strong>，完全信任 <em>MiniMax-H3 Studio Local CA</em>。</li>
        </ol>
        <div class="cert-actions">
          <button type="button" class="btn" @click="dialog?.close()">关闭</button>
          <a class="btn" :href="httpsUrl">
            <PhLockSimple :size="15" />Open HTTPS
          </a>
          <a class="btn primary" :href="caUrl">
            <PhDownloadSimple :size="15" />下载根证书
          </a>
        </div>
      </div>
    </dialog>
  </div>
</template>

<style scoped>
.transport {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex: none;
}
.transport-btn {
  padding: 3px 9px;
  font-size: 11.5px;
  gap: 4px;
  color: var(--text-2);
}

.cert-dialog {
  width: min(440px, calc(100vw - 32px));
  padding: 0;
  border: 1px solid var(--line);
  border-radius: var(--r-card);
  box-shadow: var(--shadow);
  background: var(--surface);
  color: var(--text);
}
.cert-dialog::backdrop { background: rgb(0 0 0 / 48%); }
.cert-body { display: grid; gap: 12px; padding: 20px; }
h2 { margin: 0; font-size: 17px; }
.intro { margin: 0; font-size: 13px; color: var(--text-2); line-height: 1.5; }
.steps {
  margin: 0;
  padding-left: 18px;
  display: grid;
  gap: 6px;
  font-size: 13px;
  color: var(--text);
  line-height: 1.5;
}
.cert-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 4px;
}

@media (max-width: 700px) {
  .transport { gap: 4px; }
  .transport-btn { padding: 3px 7px; font-size: 11px; }
}
</style>
