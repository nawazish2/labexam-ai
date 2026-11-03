// Recording a spoken viva answer in the browser. Browsers only allow the microphone on a
// secure page (https, or localhost); nginx serves the lab's Wi-Fi over https for this. On a
// page that isn't secure `canRecord` is false and the viva page offers typing only.

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'

export const MAX_SECONDS = 60
const TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']

export const canRecord =
  typeof window !== 'undefined' &&
  window.isSecureContext &&
  !!navigator.mediaDevices?.getUserMedia &&
  typeof MediaRecorder !== 'undefined'

export function useRecorder(onDone: (audio: Blob) => void) {
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const [levels, setLevels] = useState<number[]>([])
  const [error, setError] = useState<string | null>(null)
  const stopRef = useRef<(() => void) | null>(null)
  const active = useRef(false)
  const requestId = useRef(0)
  const done = useRef(onDone)
  useLayoutEffect(() => {
    done.current = onDone
  })
  const gone = useRef(false)

  const stop = useCallback(() => {
    requestId.current += 1
    if (stopRef.current) stopRef.current()
    else active.current = false
  }, [])

  const start = useCallback(async () => {
    if (active.current || gone.current) return
    active.current = true
    const request = ++requestId.current
    setError(null)
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      if (!gone.current && request === requestId.current) {
        active.current = false
        setError('The microphone is blocked or missing. Allow it in the browser, or type instead.')
      }
      return
    }
    if (gone.current || request !== requestId.current) {
      stream.getTracks().forEach((track) => track.stop())
      return
    }

    let audio: AudioContext | undefined
    let meter: ReturnType<typeof setInterval> | undefined
    const release = () => {
      clearInterval(meter)
      stream.getTracks().forEach((track) => track.stop())
      void audio?.close()
      stopRef.current = null
      active.current = false
    }
    try {
      const mimeType = TYPES.find((type) => MediaRecorder.isTypeSupported(type))
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
      const chunks: Blob[] = []
      recorder.ondataavailable = (event) => event.data.size > 0 && chunks.push(event.data)

      // A level meter, so the student sees the microphone hears them
      audio = new AudioContext()
      const analyser = audio.createAnalyser()
      analyser.fftSize = 256
      audio.createMediaStreamSource(stream).connect(analyser)
      const buffer = new Uint8Array(analyser.frequencyBinCount)
      const began = Date.now()
      meter = setInterval(() => {
        analyser.getByteTimeDomainData(buffer)
        let peak = 0
        for (const value of buffer) peak = Math.max(peak, Math.abs(value - 128))
        setLevels((old) => [...old, Math.min(1, peak / 64)].slice(-40))
        const elapsed = Math.floor((Date.now() - began) / 1000)
        setSeconds(elapsed)
        if (elapsed >= MAX_SECONDS) stop()
      }, 150)

      recorder.onstop = () => {
        release()
        if (!gone.current) {
          setRecording(false)
          const blob = new Blob(chunks, { type: (recorder.mimeType || 'audio/webm').split(';')[0] })
          if (blob.size > 0) done.current(blob)
        }
      }
      stopRef.current = () => recorder.state !== 'inactive' && recorder.stop()
      setLevels([])
      setSeconds(0)
      recorder.start()
      setRecording(true)
    } catch {
      release()
      setRecording(false)
      setError('The microphone could not start. Try again, or type your answer instead.')
    }
  }, [stop])

  // Leaving the page mid-recording lets go of the microphone, and sends nothing
  useEffect(() => {
    gone.current = false
    return () => {
      gone.current = true
      stop()
    }
  }, [stop])

  return { recording, seconds, levels, error, start, stop }
}
