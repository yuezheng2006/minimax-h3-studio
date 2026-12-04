import { PhCube, PhFilmStrip, PhImage, PhMusicNotes, PhTextT, PhUserFocus, PhMicrophone, PhTextAlignLeft, PhMicrophoneStage, PhWaveform } from '@phosphor-icons/vue'

// Navigation and form routing share one registry. New families add an entry here.
export const generationModes = [
  { id: 't2v', family: 'video', group: '视频', label: '文生视频', model: 'MiniMax-H3 / FastH3', icon: PhTextT },
  { id: 'i2v', family: 'video', group: '视频', label: '首尾帧生视频', model: 'MiniMax-H3 / FastH3', icon: PhFilmStrip },
  { id: 'r2v', family: 'video', group: '视频', label: '参考素材生视频', model: 'FastH3 OmniRef', icon: PhUserFocus },
  { id: 't2i', family: 'picture', imageModel: 'moss', group: '图像', label: 'MOSS-Image', model: 'MOSS-Image', hint: '生成', short: 'MO', icon: PhImage },
  { id: 'flux-klein-4b', family: 'picture', imageModel: 'flux-klein-4b', group: '图像', label: 'FLUX.2 Klein 4B', model: '4 步 · 生成与编辑', hint: '4 步 · 生成与编辑', short: 'FL', icon: PhImage },
  { id: 'qwen-image-21-turbo', family: 'picture', imageModel: 'qwen-image-21-turbo', group: '图像', label: 'Qwen Image 2.1', model: '8 步加速 · 生成与编辑', hint: '8 步加速 · 生成与编辑', short: 'QW', icon: PhImage },
  { id: 'ming-image-02-design', family: 'picture', imageModel: 'ming-image-02-design', group: '图像', label: 'Ming Image 0.2 Design', model: '12 步 · 生成与编辑', hint: '12 步 · 生成与编辑', short: 'MI', icon: PhImage },
  { id: 't2m', family: 'music', group: '音频', label: '创作音乐', model: 'MiniMax Music 3', icon: PhMusicNotes },
  { id: 'cover', family: 'cover', group: '音频', label: '歌曲翻唱', model: 'SoulX-Singer-SVC', icon: PhMicrophoneStage },
  { id: 'audio_edit', family: 'audio_edit', group: '音频', label: '编辑音频', model: 'AuK-Flash', icon: PhWaveform },
  { id: 'speech-qwen3_tts', family: 'speech', audioModel: 'qwen3_tts', group: '语音', label: 'Qwen3-TTS', model: '1.7B · 生成、克隆与设计', short: 'QT', icon: PhMicrophone },
  { id: 'speech-voxcpm2', family: 'speech', audioModel: 'voxcpm2', group: '语音', label: 'VoxCPM2', model: '生成、克隆与设计', short: 'VX', icon: PhMicrophone },
  { id: 'speech-omnivoice', family: 'speech', audioModel: 'omnivoice', group: '语音', label: 'OmniVoice', model: '多语言 · 生成、克隆与设计', short: 'OV', icon: PhMicrophone },
  { id: 'asr-qwen3_asr', family: 'asr', audioModel: 'qwen3_asr', group: '转写', label: 'Qwen3-ASR', model: '1.7B · 逐词时间对齐', short: 'QA', icon: PhTextAlignLeft },
  { id: 'i23d', family: 'mesh', group: '3D', label: '图生 3D', model: 'Pixal3D', icon: PhCube },
]
export function initialMode() {
  try {
    const saved = localStorage.getItem('h3.mode') || JSON.parse(localStorage.getItem('h3.form.v2'))?.mode
    if (generationModes.some((m) => m.id === saved)) return saved
    if (saved?.startsWith('asr-')) return 'asr-qwen3_asr'
  } catch { /* storage unavailable */ }
  return 't2v'
}

export const historyTypes = {
  video: { kind: 'video', label: '视频', empty: '生成和放大后的视频会显示在这里。' },
  picture: { kind: 'image', label: '图像', empty: '生成的图像会显示在这里。' },
  music: { kind: 'music', label: '音乐', empty: '生成的歌曲会显示在这里。' },
  cover: { kind: 'cover', label: '翻唱作品', empty: '翻唱作品会显示在这里。' },
  audio_edit: { kind: 'audio_edit', label: '音频编辑作品', empty: '编辑后的音频会显示在这里。' },
  speech: { kind: 'speech', label: '语音', empty: '生成和克隆的语音会显示在这里。' },
  asr: { kind: 'asr', label: '转写记录', empty: '转写结果会显示在这里。' },
  mesh: { kind: '3d', label: '3D 模型', empty: '生成的 3D 模型会显示在这里。' },
}

export function imageMode(model = 'moss') {
  return generationModes.find((m) => m.imageModel === model)?.id || 't2i'
}
export function historyForMode(mode) {
  const current = generationModes.find((m) => m.id === mode) || generationModes[0]
  const history = historyTypes[current.family]
  if (current.audioModel) return { ...history, audioModel: current.audioModel, label: `${current.label} ${current.family === 'speech' ? '语音' : '转写'}` }
  return current.family === 'picture'
    ? { ...history, imageModel: current.imageModel, label: `${current.label} 图像` }
    : history
}

export function audioMode(model, family = 'speech') {
  return generationModes.find((m) => m.family === family && m.audioModel === model)?.id || `${family}-${family === 'speech' ? 'qwen3_tts' : 'qwen3_asr'}`
}
