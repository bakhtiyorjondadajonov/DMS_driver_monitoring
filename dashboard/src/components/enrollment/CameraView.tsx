import { useEffect, useRef, useState } from 'react'

interface CameraViewProps {
  onReady?: () => void
  onError?: (msg: string) => void
  children?: React.ReactNode
  videoRef?: React.RefObject<HTMLVideoElement | null>
}

export function CameraView({ onReady, onError, children, videoRef: externalRef }: CameraViewProps) {
  const internalRef = useRef<HTMLVideoElement>(null)
  const videoElement = externalRef || internalRef
  const streamRef = useRef<MediaStream | null>(null)
  const [status, setStatus] = useState<'loading' | 'active' | 'error'>('loading')

  useEffect(() => {
    let cancelled = false

    async function startCamera() {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: 'user',
            width: { ideal: 1280 },
            height: { ideal: 720 },
          },
          audio: false,
        })

        if (cancelled) {
          stream.getTracks().forEach(t => t.stop())
          return
        }

        streamRef.current = stream
        if (videoElement.current) {
          videoElement.current.srcObject = stream
          await videoElement.current.play()
          setStatus('active')
          onReady?.()
        }
      } catch (err) {
        if (cancelled) return
        setStatus('error')
        const msg = err instanceof DOMException
          ? err.name === 'NotAllowedError' ? 'Camera permission denied. Please allow camera access in your browser settings.'
            : err.name === 'NotFoundError' ? 'No camera found. Please connect a camera and try again.'
            : `Camera error: ${err.message}`
          : 'Failed to access camera'
        onError?.(msg)
      }
    }

    startCamera()

    return () => {
      cancelled = true
      streamRef.current?.getTracks().forEach(t => t.stop())
      streamRef.current = null
    }
  }, [])

  return (
    <div className="relative w-full max-w-sm md:max-w-md mx-auto aspect-[3/4] rounded-2xl overflow-hidden bg-[#0a0a0a]">
      {/* Loading state */}
      {status === 'loading' && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 z-10">
          <div className="w-8 h-8 border-2 border-[var(--color-info)] border-t-transparent rounded-full animate-spin" />
          <p className="text-sm text-[var(--color-text-muted)]">Starting camera...</p>
        </div>
      )}

      <video
        ref={videoElement}
        autoPlay
        playsInline
        muted
        className="w-full h-full object-cover"
        style={{ transform: 'scaleX(-1)' }}
      />
      {status === 'active' && children}
    </div>
  )
}

/** Capture a frame from the video element as a JPEG Blob */
export function captureFrame(video: HTMLVideoElement): Promise<Blob | null> {
  return new Promise(resolve => {
    const canvas = document.createElement('canvas')
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
    const ctx = canvas.getContext('2d')
    if (!ctx) { resolve(null); return }

    ctx.translate(canvas.width, 0)
    ctx.scale(-1, 1)
    ctx.drawImage(video, 0, 0)

    canvas.toBlob(blob => resolve(blob), 'image/jpeg', 0.92)
  })
}
