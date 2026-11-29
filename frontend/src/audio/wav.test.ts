import { describe, expect, it } from "vitest"

import { concatFloat32, downsample, encodeWav, rms } from "./wav"

describe("wav helpers", () => {
  it("concatenates chunks", () => {
    const out = concatFloat32([new Float32Array([1, 2]), new Float32Array([3])])
    expect(Array.from(out)).toEqual([1, 2, 3])
  })

  it("downsamples by averaging", () => {
    const out = downsample(new Float32Array([0, 1, 0, 1, 0, 1, 0, 1]), 32000, 16000)
    expect(out.length).toBe(4)
    expect(out[0]).toBeCloseTo(0.5)
  })

  it("computes rms", () => {
    expect(rms(new Float32Array([0.5, -0.5]))).toBeCloseTo(0.5)
    expect(rms(new Float32Array())).toBe(0)
  })

  it("encodes a valid 16-bit mono wav header", async () => {
    const blob = encodeWav(new Float32Array([0, 0.5, -0.5]), 16000)
    const buf = new DataView(await blob.arrayBuffer())
    const tag = String.fromCharCode(buf.getUint8(0), buf.getUint8(1), buf.getUint8(2), buf.getUint8(3))
    expect(tag).toBe("RIFF")
    expect(buf.getUint16(22, true)).toBe(1)
    expect(buf.getUint32(24, true)).toBe(16000)
    expect(buf.getUint32(40, true)).toBe(6)
    expect(blob.size).toBe(44 + 6)
  })
})
