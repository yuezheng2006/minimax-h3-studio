<script setup>
import { computed, ref, toRefs } from 'vue'
import { useDraft, useJobSubmission, fileFrom } from '../../composables/useGeneration'
import FormFooter from './FormFooter.vue'
import ImageDrop from '../ImageDrop.vue'
const props = defineProps({ mesh: Object, ready: Boolean })
const emit = defineEmits(['created'])
const meshFile = ref(null)
const draft = useDraft('mesh', { meshResolution: 1024, textureSize: 2048, removeBackground: true })
const { meshResolution, textureSize, removeBackground } = toRefs(draft)
const { seed, submitting, error, send } = useJobSubmission(emit)
const canSubmit = computed(() => props.ready && !submitting.value && !!meshFile.value)
function submit() {
  if (canSubmit.value) return send({ kind: '3d', image: meshFile.value, mesh_resolution: meshResolution.value,
    texture_size: textureSize.value, remove_background: removeBackground.value })
}
async function reuse(job, { withSeed = true } = {}) {
  try {
    meshResolution.value = job.mesh_options?.resolution || 1024
    textureSize.value = job.mesh_options?.texture_size || 2048
    removeBackground.value = job.mesh_options?.remove_background ?? true
    seed.value = withSeed && job.seed != null ? String(job.seed) : ''
    meshFile.value = await fileFrom(job.image_url, job.image)
  } catch (e) { error.value = e.message }
}
async function useAs3D(job) {
  try { meshFile.value = await fileFrom(job.picture_url, job.picture) }
  catch (e) { error.value = e.message }
}
defineExpose({ reuse, useAs3D })
</script>
<template>
  <form class="generation-form" @submit.prevent="submit">

      <div class="field composer-attachment">
        <label class="field-label">源图像<span class="aside">单个完整可见的物体</span></label>
        <ImageDrop v-model="meshFile" label="3D 源图像" placeholder="拖入图像或点击选择" />
        <p class="help">请上传单个物体的清晰照片或插画，支持透明背景 PNG。</p>
      </div>
      <div class="field">
        <span class="field-label">几何细节</span>
        <div class="pills">
          <button v-for="r in mesh?.resolutions || [1024, 1536]" :key="r" type="button" class="btn" :class="{ selected: meshResolution === r }" :aria-pressed="meshResolution === r" @click="meshResolution = r">{{ r }}<template v-if="r === 1024"> · Standard</template><template v-else> · Fine</template></button>
        </div>
      </div>
      <div class="field">
        <span class="field-label">纹理尺寸</span>
        <div class="pills">
          <button v-for="r in mesh?.texture_sizes || [1024, 2048, 4096]" :key="r" type="button" class="btn" :class="{ selected: textureSize === r }" :aria-pressed="textureSize === r" @click="textureSize = r">{{ r / 1024 }}K</button>
        </div>
      </div>
      <label class="help"><input v-model="removeBackground" type="checkbox" /> 自动移除背景</label>
      <p class="help">图片已有透明背景时可关闭此项。输出为包含几何与 PBR 材质的 GLB 文件，支持旋转预览和下载。</p>

    <FormFooter v-model:seed="seed" :ready="ready" :submitting="submitting" :can-submit="canSubmit" :error="error" label="生成 3D 模型">
      <span class="mono">GLB · {{ textureSize / 1024 }}K 纹理</span><span class="muted">约几分钟</span>
    </FormFooter>
  </form>
</template>
