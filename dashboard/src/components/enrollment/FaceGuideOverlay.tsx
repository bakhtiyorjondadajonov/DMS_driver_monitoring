interface FaceGuideOverlayProps {
  instruction: string
  countdown: number | null
  state: 'waiting' | 'ready' | 'capturing' | 'captured'
  stepLabel: string
  stepNumber: number
  totalSteps: number
}

export function FaceGuideOverlay({
  instruction, countdown, state, stepLabel, stepNumber, totalSteps,
}: FaceGuideOverlayProps) {
  const isActive = state === 'capturing' || state === 'ready'
  const isCaptured = state === 'captured'

  const borderColor =
    isCaptured ? 'rgba(59, 130, 246, 1)' :
    state === 'capturing' ? 'rgba(34, 197, 94, 1)' :
    state === 'ready' ? 'rgba(34, 197, 94, 0.8)' :
    'rgba(148, 163, 184, 0.4)'

  const glowColor =
    isCaptured ? '0 0 30px rgba(59, 130, 246, 0.5), inset 0 0 30px rgba(59, 130, 246, 0.1)' :
    isActive ? '0 0 25px rgba(34, 197, 94, 0.4), inset 0 0 25px rgba(34, 197, 94, 0.05)' :
    'none'

  return (
    <div className="absolute inset-0 pointer-events-none select-none">
      {/* Dark vignette overlay with oval cutout */}
      <div
        className="absolute inset-0"
        style={{
          background: `radial-gradient(ellipse 48% 58% at 50% 42%, transparent 97%, rgba(0,0,0,0.75) 100%)`,
        }}
      />

      {/* Corner brackets for positioning guide */}
      <svg className="absolute inset-0 w-full h-full" viewBox="0 0 300 400" fill="none">
        {/* Top-left */}
        <path d="M75 70 L75 50 Q75 40 85 40 L105 40" stroke={borderColor} strokeWidth="2" strokeLinecap="round" style={{ transition: 'stroke 0.4s' }} />
        {/* Top-right */}
        <path d="M225 70 L225 50 Q225 40 215 40 L195 40" stroke={borderColor} strokeWidth="2" strokeLinecap="round" style={{ transition: 'stroke 0.4s' }} />
        {/* Bottom-left */}
        <path d="M75 330 L75 350 Q75 360 85 360 L105 360" stroke={borderColor} strokeWidth="2" strokeLinecap="round" style={{ transition: 'stroke 0.4s' }} />
        {/* Bottom-right */}
        <path d="M225 330 L225 350 Q225 360 215 360 L195 360" stroke={borderColor} strokeWidth="2" strokeLinecap="round" style={{ transition: 'stroke 0.4s' }} />
      </svg>

      {/* Oval face guide */}
      <div
        className="absolute left-1/2 -translate-x-1/2"
        style={{
          top: '8%',
          width: '60%',
          aspectRatio: '3/4',
          borderRadius: '50%',
          border: `2.5px solid ${borderColor}`,
          boxShadow: glowColor,
          transition: 'border-color 0.4s, box-shadow 0.4s',
        }}
      />

      {/* Step indicator at top */}
      <div className="absolute top-3 left-0 right-0 flex justify-center gap-1.5">
        {Array.from({ length: totalSteps }, (_, i) => (
          <div
            key={i}
            className="h-1 rounded-full transition-all duration-300"
            style={{
              width: i === stepNumber ? '24px' : '8px',
              backgroundColor: i < stepNumber
                ? 'var(--color-safe)'
                : i === stepNumber
                  ? 'var(--color-info)'
                  : 'rgba(255,255,255,0.3)',
            }}
          />
        ))}
      </div>

      {/* Step label badge */}
      <div className="absolute top-8 left-0 right-0 text-center">
        <span className="text-[10px] uppercase tracking-widest text-white/60 font-medium">
          {stepLabel}
        </span>
      </div>

      {/* Main instruction */}
      <div className="absolute bottom-16 left-0 right-0 text-center px-4">
        <div className="inline-flex flex-col items-center gap-2 bg-black/60 backdrop-blur-sm rounded-2xl px-6 py-3">
          {/* Direction arrow for left/right */}
          {instruction.includes('LEFT') && (
            <span className="text-2xl animate-pulse">\u2190</span>
          )}
          {instruction.includes('RIGHT') && (
            <span className="text-2xl animate-pulse">\u2192</span>
          )}
          <p className="text-white text-sm font-medium leading-snug">
            {instruction}
          </p>
          {state === 'waiting' && (
            <p className="text-white/50 text-xs">Preparing...</p>
          )}
          {state === 'ready' && !countdown && (
            <p className="text-[var(--color-safe)] text-xs font-medium">Ready</p>
          )}
        </div>
      </div>

      {/* Countdown overlay */}
      {countdown !== null && (
        <div className="absolute inset-0 flex items-center justify-center">
          <div
            className="w-24 h-24 rounded-full bg-black/60 backdrop-blur-md flex items-center justify-center"
            style={{
              border: '3px solid var(--color-safe)',
              boxShadow: '0 0 40px rgba(34, 197, 94, 0.3)',
              animation: 'pulse 1s ease-in-out infinite',
            }}
          >
            <span className="text-white text-5xl font-bold font-[var(--font-display)]">
              {countdown}
            </span>
          </div>
        </div>
      )}

      {/* Capture flash */}
      {isCaptured && (
        <div
          className="absolute inset-0 bg-white/40"
          style={{ animation: 'captureFlash 0.5s ease-out forwards' }}
        />
      )}
    </div>
  )
}
