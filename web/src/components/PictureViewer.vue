<script setup>
import { computed, ref } from 'vue'
import { PhArrowSquareOut, PhDownloadSimple, PhX } from '@phosphor-icons/vue'
import MediaShareButton from './MediaShareButton.vue'
import { canShareFile, isTouchDevice } from '../mediaSave'

const props = defineProps({
  src: { type: String, required: true },
  alt: { type: String, default: '' },
  filename: { type: String, required: true },
})

const dialog = ref(null)
const showLongPressHint = computed(() => isTouchDevice() && !canShareFile('image/png', props.filename))

function open() {
  dialog.value?.showModal()
}

function close() {
  dialog.value?.close()
}
</script>

<template>
  <!-- Keep the image outside any <a> or <button> so iOS Safari offers "Save to Photos" on long press. -->
  <img
    class="picture"
    :src="src"
    :alt="alt"
    loading="lazy"
    role="button"
    tabindex="0"
    @click="open"
    @keydown.enter.prevent="open"
    @keydown.space.prevent="open"
  />
  <dialog ref="dialog" class="lightbox" :aria-label="alt || 'Picture preview'" @click.self="close">
    <div class="lightbox-shell" @click.self="close">
      <div class="lightbox-bar">
        <span v-if="showLongPressHint" class="hint">长按图像以保存到照片</span>
        <div class="bar-actions">
          <MediaShareButton :url="src" :filename="filename" mime="image/png" label="保存到照片" />
          <a class="btn small" :href="src" :download="filename">
            <PhDownloadSimple :size="14" />下载
          </a>
          <a class="btn icon small" :href="src" target="_blank" rel="noopener" aria-label="打开原图" title="打开原图">
            <PhArrowSquareOut :size="14" />
          </a>
          <button type="button" class="btn icon small" aria-label="关闭" title="关闭" @click="close">
            <PhX :size="14" />
          </button>
        </div>
      </div>
      <div class="lightbox-stage" @click.self="close">
        <img class="lightbox-img" :src="src" :alt="alt" />
      </div>
    </div>
  </dialog>
</template>

<style scoped>
.picture {
  width: 100%; height: 100%; display: block; object-fit: contain; background: var(--screen);
  cursor: zoom-in;
  -webkit-touch-callout: default;
  user-select: auto;
}

.lightbox {
  width: 100vw; height: 100dvh; max-width: 100vw; max-height: 100dvh;
  margin: 0; padding: 0; border: 0; background: transparent; color: #f2f3f5;
  overflow: hidden;
}
.lightbox::backdrop { background: rgb(8 9 11 / 92%); }

.lightbox-shell {
  display: flex; flex-direction: column; width: 100%; height: 100%;
  padding: calc(12px + var(--safe-top)) calc(12px + var(--safe-right)) calc(12px + var(--safe-bottom)) calc(12px + var(--safe-left));
  gap: 10px;
}

.lightbox-bar {
  display: flex; align-items: center; justify-content: flex-end; gap: 10px; flex-wrap: wrap;
}
.hint {
  margin-right: auto; font-size: 12px; color: rgb(242 243 245 / 78%);
}
.bar-actions { display: flex; align-items: center; gap: 6px; margin-left: auto; }
.small { padding: 4px 11px; font-size: 12px; }
.icon.small { padding: 5px; }

.lightbox-stage {
  flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center;
}
.lightbox-img {
  max-width: 100%; max-height: 100%; width: auto; height: auto; object-fit: contain;
  border-radius: 6px;
  -webkit-touch-callout: default;
  user-select: auto;
}
</style>
