/** TypeScript interfaces matching the FastAPI backend response schemas */

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

// Sessions
export interface Session {
  session_id: string
  started_at: number
  ended_at: number | null
  driver_user_id: string | null
  status: string
  total_duration_s: number | null
}

export interface SessionDetail extends Session {
  event_count: number
  summary_json: string | null
}

export interface MinuteAggregation {
  minute_index: number
  ts_start: number
  perclos: number
  avg_attention: number | null
  min_attention: number | null
  avg_ear: number | null
  blink_rate: number
  gaze_forward_pct: number
  drowsy_count: number
  microsleep_count: number
  distraction_count: number
  face_detected_pct: number
  occlusion_pct: number
}

// Events
export interface DmsEvent {
  event_id: number
  session_id: string
  timestamp_ms: number
  kind: string
  event_type: string
  level: string
  payload_json: string | null
  thumbnail_url: string | null
}

// Users
export interface User {
  user_id: string
  name: string
  role: string
  enrolled_at: number
  auto_enrolled: boolean
  profile_photo_url: string | null
}

export interface UserDetail extends User {
  enrolled_by: string | null
  embedding_count: number
}

export interface EnrollmentResult {
  user_id: string
  name: string
  role: string
  status: string
  photo_count: number
  embedding_count: number
  profile_photo_url: string | null
}

// Permits
export interface Permit {
  permit_id: string
  user_id: string
  granted_at: number
  expires_at: number | null
  duration_label: string
  granted_by: string
  revoked: boolean
  revoked_at: number | null
}

// Alerts
export interface AlertClassifyResult {
  event_id: number
  action: string
  enrolled_user_id: string | null
}

// Suggestions
export interface Suggestion {
  kind: string
  message: string
  severity: number
  triggered_at_minute: number
  active: boolean
}

// System
export interface SystemStatus {
  status: string
  platform: string
  uptime_s: number
  version: string
}

export interface VersionInfo {
  version: string
  python: string
  fastapi: string
}

// Pairing
export interface PairResponse {
  token: string
  token_id: string
}

export interface PairingStatus {
  pairing_required: boolean
  code_available: boolean
}

export interface SetupStatus {
  pairing_required: boolean
  code_available: boolean
  has_enrolled_users: boolean
  pipeline_running: boolean
  onboarding_complete: boolean
}
