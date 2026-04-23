import { useState, useRef, useCallback, useEffect } from 'react'
import { CameraView, captureFrame } from './CameraView'
import { FaceGuideOverlay } from './FaceGuideOverlay'
import { PhotoReview } from './PhotoReview'
import { apiUpload } from '../../lib/api'
import type { EnrollmentResult } from '../../types/api'

type Step = 'capture_front' | 'capture_left' | 'capture_right' | 'review' | 'uploading' | 'done' | 'error'

const STEPS: { step: Step; instruction: string; label: string; hint: string }[] = [
  {
    step: 'capture_front',
    instruction: 'Look straight at the camera',
    label: 'Front',
    hint: 'Position your face within the oval guide and look directly at the camera.',
  },
  {
    step: 'capture_left',
    instruction: 'Turn your head slightly LEFT',
    label: 'Left Profile',
    hint: 'Slowly turn your head to the left. Keep your eyes visible.',
  },
  {
    step: 'capture_right',
    instruction: 'Turn your head slightly RIGHT',
    label: 'Right Profile',
    hint: 'Slowly turn your head to the right. Keep your eyes visible.',
  },
]

const COUNTDOWN_SECONDS = 3

interface FaceEnrollmentProps {
  name: string
  role: string
  onComplete: (result: EnrollmentResult) => void
  onCancel: () => void
}

export function FaceEnrollment({ name, role, onComplete, onCancel }: FaceEnrollmentProps) {
  const [step, setStep] = useState<Step>('capture_front')
  const [stepIndex, setStepIndex] = useState(0)
  const [countdown, setCountdown] = useState<number | null>(null)
  const [guideState, setGuideState] = useState<'waiting' | 'ready' | 'capturing' | 'captured'>('waiting')
  const [photos, setPhotos] = useState<Blob[]>([])
  const [error, setError] = useState('')
  const [cameraReady, setCameraReady] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [showPosePreview, setShowPosePreview] = useState(true)

  const videoRef = useRef<HTMLVideoElement>(null)
  const countdownRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Show pose instruction for 2s before starting countdown
  useEffect(() => {
    if (!cameraReady || !showPosePreview) return
    if (step === 'review' || step === 'done' || step === 'error' || step === 'uploading') return

    const timer = setTimeout(() => {
      setShowPosePreview(false)
      setGuideState('ready')
      // Brief pause then start countdown
      setTimeout(() => startCountdown(), 800)
    }, 2000)

    return () => clearTimeout(timer)
  }, [cameraReady, showPosePreview, step])

  // Cleanup countdown on unmount
  useEffect(() => {
    return () => {
      if (countdownRef.current) clearInterval(countdownRef.current)
    }
  }, [])

  function startCountdown() {
    setCountdown(COUNTDOWN_SECONDS)
    setGuideState('capturing')

    let remaining = COUNTDOWN_SECONDS
    countdownRef.current = setInterval(() => {
      remaining--
      if (remaining <= 0) {
        if (countdownRef.current) clearInterval(countdownRef.current)
        setCountdown(null)
        doCapture()
      } else {
        setCountdown(remaining)
      }
    }, 1000)
  }

  const doCapture = useCallback(async () => {
    if (!videoRef.current) return

    setGuideState('captured')
    const blob = await captureFrame(videoRef.current)

    if (!blob) {
      setError('Failed to capture photo. Please try again.')
      setStep('error')
      return
    }

    const newPhotos = [...photos, blob]
    setPhotos(newPhotos)

    // Transition to next step after capture flash
    setTimeout(() => {
      const nextIndex = stepIndex + 1
      if (nextIndex >= STEPS.length) {
        setStep('review')
      } else {
        setStepIndex(nextIndex)
        setStep(STEPS[nextIndex].step)
        setGuideState('waiting')
        setShowPosePreview(true)
        // Camera stays running, just reset readiness flag briefly
        setCameraReady(false)
        setTimeout(() => setCameraReady(true), 200)
      }
    }, 700)
  }, [photos, stepIndex])

  async function handleConfirm() {
    setUploading(true)
    setStep('uploading')

    try {
      const formData = new FormData()
      formData.append('name', name)
      formData.append('role', role)
      photos.forEach((blob, i) => {
        formData.append('photos', blob, `capture_${i}.jpg`)
      })

      const result = await apiUpload<EnrollmentResult>('/api/v1/users/enroll', formData)
      setStep('done')
      onComplete(result)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Enrollment failed')
      setStep('error')
    } finally {
      setUploading(false)
    }
  }

  function handleRetake() {
    setPhotos([])
    setStepIndex(0)
    setStep('capture_front')
    setGuideState('waiting')
    setCountdown(null)
    setShowPosePreview(true)
    setCameraReady(false)
    setTimeout(() => setCameraReady(true), 200)
  }

  function handleManualCapture() {
    if (countdownRef.current) clearInterval(countdownRef.current)
    setCountdown(null)
    doCapture()
  }

  const currentStepInfo = STEPS[stepIndex]

  if (step === 'review') {
    return (
      <PhotoReview
        photos={photos}
        labels={STEPS.map(s => s.label)}
        onConfirm={handleConfirm}
        onRetake={handleRetake}
        loading={uploading}
      />
    )
  }

  if (step === 'uploading') {
    return (
      <div className="text-center py-12">
        <div className="w-10 h-10 mx-auto mb-4 border-2 border-[var(--color-info)] border-t-transparent rounded-full animate-spin" />
        <p className="text-sm text-[var(--color-text-secondary)]">Enrolling {name}...</p>
        <p className="text-xs text-[var(--color-text-muted)] mt-1">Processing face data</p>
      </div>
    )
  }

  if (step === 'done') {
    return (
      <div className="text-center py-12">
        <div className="w-14 h-14 mx-auto mb-4 rounded-full bg-[var(--color-safe-bg)] flex items-center justify-center">
          <span className="text-[var(--color-safe)] text-2xl">{'\u2713'}</span>
        </div>
        <p className="text-[var(--color-safe)] font-semibold text-lg">Enrolled Successfully</p>
        <p className="text-sm text-[var(--color-text-muted)] mt-1">{name} can now be recognized</p>
      </div>
    )
  }

  if (step === 'error') {
    return (
      <div className="text-center py-12">
        <div className="w-14 h-14 mx-auto mb-4 rounded-full bg-[var(--color-danger-bg)] flex items-center justify-center">
          <span className="text-[var(--color-danger)] text-2xl">!</span>
        </div>
        <p className="text-[var(--color-danger)] font-semibold">{error}</p>
        <div className="flex justify-center gap-3 mt-4">
          <button
            onClick={onCancel}
            className="px-5 py-2 text-sm text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)] transition-colors"
          >
            Cancel
          </button>
          <button
            onClick={handleRetake}
            className="px-6 py-2 text-sm font-medium bg-[var(--color-info)] text-white rounded-lg hover:brightness-110 transition-all"
          >
            Try Again
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {/* Camera with overlay */}
      <CameraView
        videoRef={videoRef}
        onReady={() => setCameraReady(true)}
        onError={(msg) => { setError(msg); setStep('error') }}
      >
        <FaceGuideOverlay
          instruction={currentStepInfo?.instruction ?? ''}
          countdown={countdown}
          state={guideState}
          stepLabel={currentStepInfo?.label ?? ''}
          stepNumber={stepIndex}
          totalSteps={STEPS.length}
        />

        {/* Pose instruction overlay — shown before each capture */}
        {showPosePreview && cameraReady && (
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-20">
            <div className="text-center px-6 max-w-xs">
              <div className="w-12 h-12 mx-auto mb-3 rounded-full bg-[var(--color-info-bg)] flex items-center justify-center">
                <span className="text-[var(--color-info)] text-lg font-bold font-[var(--font-display)]">
                  {stepIndex + 1}
                </span>
              </div>
              <p className="text-white font-semibold text-sm md:text-base mb-2">
                {currentStepInfo?.label}
              </p>
              <p className="text-white/70 text-sm leading-relaxed">
                {currentStepInfo?.hint}
              </p>
              <p className="text-white/40 text-xs mt-3">Starting in a moment...</p>
            </div>
          </div>
        )}
      </CameraView>

      {/* Controls */}
      <div className="flex items-center justify-between max-w-sm md:max-w-md mx-auto">
        <button
          onClick={onCancel}
          className="px-4 py-2 text-sm text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)] transition-colors"
        >
          Cancel
        </button>

        <p className="text-xs text-[var(--color-text-muted)]">
          {stepIndex + 1} / {STEPS.length}
        </p>

        <button
          onClick={handleManualCapture}
          disabled={!cameraReady || showPosePreview}
          className="px-4 md:px-5 py-2.5 text-xs md:text-sm font-medium bg-[var(--color-bg-card)] border border-[var(--color-border)] rounded-lg hover:bg-[var(--color-bg-hover)] disabled:opacity-30 transition-all"
        >
          Capture Now
        </button>
      </div>
    </div>
  )
}
