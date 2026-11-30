/** Microphone -> 16 kHz mono WAV using an AudioWorklet (falls back to ScriptProcessor). */

import { concatFloat32, downsample, encodeWav } from "./wav"

export const TARGET_RATE = 16000

export type RecorderSupport = { ok: true } | { ok: false; reason: "insecure" | "no-media" | "no-audio" }

export function recorderSupport(): RecorderSupport {
  if (typeof window === "undefined") return { ok: false, reason: "no-audio" }
  if (!window.isSecureContext) return { ok: false, reason: "insecure" }
  if (!navigator.mediaDevices?.getUserMedia) return { ok: false, reason: "no-media" }
  if (!("AudioContext" in window || "webkitAudioContext" in window)) return { ok: false, reason: "no-audio" }
  return { ok: true }
}

export class WavRecorder {
  onLevel?: (rms: number) => void
  private ctx: AudioContext | null = null
  private stream: MediaStream | null = null
  private node: AudioWorkletNode | ScriptProcessorNode | null = null
  private source: MediaStreamAudioSourceNode | null = null
  private chunks: Float32Array[] = []
  private sampleRate = TARGET_RATE
  private startedAt = 0

  get isRecording(): boolean {
    return this.ctx !== null
  }

  get elapsedSeconds(): number {
    return this.startedAt ? (performance.now() - this.startedAt) / 1000 : 0
  }

  async start(): Promise<void> {
    const support = recorderSupport()
    if (!support.ok) throw new Error(support.reason)
    this.chunks = []
    // Create and resume the context synchronously inside the tap (iOS Safari only unlocks audio
    // within the user gesture), at the device's native rate: a forced 16 kHz context breaks
    // createMediaStreamSource on Firefox and has given silent/garbled capture on Safari.
    // We downsample to 16 kHz ourselves in stop().
    const Ctor = (window.AudioContext ||
      (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext) as typeof AudioContext
    const ctx = new Ctor()
    const resumed = ctx.state === "suspended" ? ctx.resume() : Promise.resolve()
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: false, noiseSuppression: true, autoGainControl: true },
        video: false,
      })
      await resumed
    } catch (err) {
      await ctx.close().catch(() => undefined)
      throw err
    }
    this.ctx = ctx
    this.sampleRate = this.ctx.sampleRate
    this.source = this.ctx.createMediaStreamSource(this.stream)
    const sink = this.ctx.createGain()
    sink.gain.value = 0 // keep the graph alive without playing the mic back

    if (this.ctx.audioWorklet) {
      await this.ctx.audioWorklet.addModule("/worklets/recorder-processor.js")
      const node = new AudioWorkletNode(this.ctx, "recorder-processor", { numberOfInputs: 1, numberOfOutputs: 1 })
      node.port.onmessage = (e: MessageEvent) => {
        const data = e.data as { type: string; samples?: Float32Array; rms?: number }
        if (data.type === "chunk" && data.samples) this.chunks.push(data.samples)
        else if (data.type === "level" && typeof data.rms === "number") this.onLevel?.(data.rms)
      }
      this.node = node
    } else {
      // Legacy fallback (deprecated API, still present in older WebViews)
      const proc = this.ctx.createScriptProcessor(4096, 1, 1)
      let blocks = 0
      let acc = 0
      proc.onaudioprocess = (ev) => {
        const ch = ev.inputBuffer.getChannelData(0)
        this.chunks.push(new Float32Array(ch))
        let s = 0
        for (let i = 0; i < ch.length; i++) s += ch[i] * ch[i]
        acc += s / ch.length
        if (++blocks >= 2) {
          this.onLevel?.(Math.sqrt(acc / blocks))
          blocks = 0
          acc = 0
        }
      }
      this.node = proc
    }
    this.source.connect(this.node)
    this.node.connect(sink)
    sink.connect(this.ctx.destination)
    this.startedAt = performance.now()
  }

  async stop(): Promise<{ blob: Blob; seconds: number }> {
    if (!this.ctx) throw new Error("not recording")
    if (this.node instanceof AudioWorkletNode) {
      this.node.port.postMessage({ type: "flush" })
      await new Promise((r) => setTimeout(r, 60))
    }
    try {
      this.source?.disconnect()
      this.node?.disconnect()
    } catch {
      /* already disconnected */
    }
    this.stream?.getTracks().forEach((t) => t.stop())
    await this.ctx.close().catch(() => undefined)
    const samples = concatFloat32(this.chunks)
    const pcm = this.sampleRate === TARGET_RATE ? samples : downsample(samples, this.sampleRate, TARGET_RATE)
    const seconds = pcm.length / TARGET_RATE
    this.ctx = null
    this.node = null
    this.source = null
    this.stream = null
    this.startedAt = 0
    this.chunks = []
    return { blob: encodeWav(pcm, TARGET_RATE), seconds }
  }

  async cancel(): Promise<void> {
    if (!this.ctx) return
    await this.stop().catch(() => undefined)
  }
}
