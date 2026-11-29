/** PCM helpers: concatenate, downsample and encode 16-bit mono WAV. Pure functions (unit tested). */

export function concatFloat32(chunks: Float32Array[]): Float32Array {
  const total = chunks.reduce((n, c) => n + c.length, 0)
  const out = new Float32Array(total)
  let off = 0
  for (const c of chunks) {
    out.set(c, off)
    off += c.length
  }
  return out
}

/** Simple averaging downsampler (good enough for speech; the browser usually gives us 16 kHz directly). */
export function downsample(samples: Float32Array, fromRate: number, toRate: number): Float32Array {
  if (fromRate === toRate) return samples
  if (toRate > fromRate) throw new Error("upsampling not supported")
  const ratio = fromRate / toRate
  const n = Math.floor(samples.length / ratio)
  const out = new Float32Array(n)
  let pos = 0
  for (let i = 0; i < n; i++) {
    const next = Math.min(samples.length, Math.round((i + 1) * ratio))
    let acc = 0
    let count = 0
    for (let j = pos; j < next; j++) {
      acc += samples[j]
      count++
    }
    out[i] = count ? acc / count : 0
    pos = next
  }
  return out
}

export function rms(samples: Float32Array): number {
  if (samples.length === 0) return 0
  let acc = 0
  for (let i = 0; i < samples.length; i++) acc += samples[i] * samples[i]
  return Math.sqrt(acc / samples.length)
}

export function encodeWav(samples: Float32Array, sampleRate: number): Blob {
  const bytesPerSample = 2
  const buffer = new ArrayBuffer(44 + samples.length * bytesPerSample)
  const view = new DataView(buffer)
  const writeString = (off: number, s: string) => {
    for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i))
  }
  writeString(0, "RIFF")
  view.setUint32(4, 36 + samples.length * bytesPerSample, true)
  writeString(8, "WAVE")
  writeString(12, "fmt ")
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true) // PCM
  view.setUint16(22, 1, true) // mono
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * bytesPerSample, true)
  view.setUint16(32, bytesPerSample, true)
  view.setUint16(34, 16, true)
  writeString(36, "data")
  view.setUint32(40, samples.length * bytesPerSample, true)
  let off = 44
  for (let i = 0; i < samples.length; i++, off += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]))
    view.setInt16(off, s < 0 ? s * 0x8000 : s * 0x7fff, true)
  }
  return new Blob([buffer], { type: "audio/wav" })
}
