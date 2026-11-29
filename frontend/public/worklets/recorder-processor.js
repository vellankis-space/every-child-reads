/* AudioWorklet processor: forwards mono PCM frames to the main thread and reports RMS levels.
   Lives in /public so it is served as a plain script (worklets cannot be bundled modules). */
class RecorderProcessor extends AudioWorkletProcessor {
  constructor() {
    super()
    this.buffer = new Float32Array(4096)
    this.offset = 0
    this.blocks = 0
    this.levelAcc = 0
    this.port.onmessage = (e) => {
      if (e.data && e.data.type === "flush") this.flush()
    }
  }

  flush() {
    if (this.offset > 0) {
      this.port.postMessage({ type: "chunk", samples: this.buffer.slice(0, this.offset) }, [])
      this.offset = 0
    }
  }

  process(inputs) {
    const input = inputs[0]
    if (!input || input.length === 0) return true
    const ch = input[0]
    if (!ch) return true
    let sum = 0
    for (let i = 0; i < ch.length; i++) {
      const v = ch[i]
      sum += v * v
      this.buffer[this.offset++] = v
      if (this.offset === this.buffer.length) this.flush()
    }
    this.levelAcc += sum / ch.length
    this.blocks += 1
    if (this.blocks >= 8) {
      this.port.postMessage({ type: "level", rms: Math.sqrt(this.levelAcc / this.blocks) })
      this.blocks = 0
      this.levelAcc = 0
    }
    return true
  }
}

registerProcessor("recorder-processor", RecorderProcessor)
