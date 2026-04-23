import { useMemo, useEffect } from 'react'

interface PhotoReviewProps {
  photos: Blob[]
  labels: string[]
  onConfirm: () => void
  onRetake: () => void
  loading: boolean
}

export function PhotoReview({ photos, labels, onConfirm, onRetake, loading }: PhotoReviewProps) {
  const urls = useMemo(
    () => photos.map(blob => URL.createObjectURL(blob)),
    [photos],
  )

  // Cleanup object URLs on unmount
  useEffect(() => {
    return () => { urls.forEach(url => URL.revokeObjectURL(url)) }
  }, [urls])

  return (
    <div className="w-full max-w-sm md:max-w-md mx-auto">
      <div className="text-center mb-5">
        <div className="w-10 h-10 mx-auto mb-2 rounded-full bg-[var(--color-safe-bg)] flex items-center justify-center">
          <span className="text-[var(--color-safe)] text-lg">{'\u2713'}</span>
        </div>
        <h3 className="text-lg font-semibold">Review Your Photos</h3>
        <p className="text-sm text-[var(--color-text-muted)] mt-1">
          Make sure your face is clearly visible in all photos
        </p>
      </div>

      <div className="grid grid-cols-3 gap-2 md:gap-3 mb-4 md:mb-6">
        {urls.map((url, i) => (
          <div key={i} className="space-y-2">
            <div className="relative group">
              <img
                src={url}
                alt={labels[i]}
                className="w-full aspect-[3/4] object-cover rounded-xl border-2 border-[var(--color-border)] group-hover:border-[var(--color-info)] transition-colors"
              />
              <div className="absolute top-1.5 left-1.5 md:top-2 md:left-2 px-1.5 md:px-2 py-0.5 bg-black/60 backdrop-blur-sm rounded text-[9px] md:text-[10px] text-white font-medium uppercase tracking-wide">
                {labels[i]}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="flex gap-3">
        <button
          onClick={onRetake}
          disabled={loading}
          className="flex-1 py-2.5 md:py-3 text-sm font-medium border border-[var(--color-border)] rounded-xl text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-hover)] transition-colors disabled:opacity-40"
        >
          Retake All
        </button>
        <button
          onClick={onConfirm}
          disabled={loading}
          className="flex-1 py-2.5 md:py-3 text-sm font-medium bg-[var(--color-safe)] text-white rounded-xl hover:brightness-110 transition-all disabled:opacity-40"
        >
          {loading ? (
            <span className="flex items-center justify-center gap-2">
              <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              Enrolling...
            </span>
          ) : (
            'Confirm & Enroll'
          )}
        </button>
      </div>
    </div>
  )
}
