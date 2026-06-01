// ─── API Response Wrappers ────────────────────────────────────────────────────

export interface ApiResponse<T = unknown> {
  success: boolean
  data: T
  message?: string
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  size: number
  pages: number
  has_next: boolean
  has_prev: boolean
}

export interface ApiError {
  message: string
  statusCode: number
  code?: string
  errors?: Record<string, string[]>
}

export interface PaginationParams {
  page?: number
  size?: number
}

// ─── User ─────────────────────────────────────────────────────────────────────

export interface User {
  id: string
  email: string
  first_name: string
  last_name: string
  avatar_url: string | null
  is_active: boolean
  is_verified: boolean
  is_superuser: boolean
  created_at: string
  updated_at: string
}

export interface UserProfile extends User {
  full_name: string
}

// ─── Authentication ────────────────────────────────────────────────────────────

export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest {
  email: string
  password: string
  first_name: string
  last_name: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: 'bearer'
  expires_in: number
}

export interface ForgotPasswordRequest {
  email: string
}

export interface ResetPasswordRequest {
  token: string
  new_password: string
}

export interface VerifyEmailRequest {
  token: string
}

export interface PasswordChangeRequest {
  current_password: string
  new_password: string
}

// ─── Project ──────────────────────────────────────────────────────────────────

export type ProjectStatus = 'active' | 'archived' | 'deleted'
export type ProjectRole = 'owner' | 'admin' | 'member' | 'viewer'

export interface Project {
  id: string
  owner_id: string
  name: string
  description: string | null
  status: ProjectStatus
  github_repo_url: string | null
  is_public: boolean
  settings: Record<string, unknown>
  created_at: string
  updated_at: string
  owner?: User
  member_count?: number
}

export interface ProjectListItem {
  id: string
  name: string
  description: string | null
  status: ProjectStatus
  github_repo_url: string | null
  member_count: number
  created_at: string
  updated_at: string
  owner: Pick<User, 'id' | 'first_name' | 'last_name' | 'avatar_url'>
}

export interface ProjectMember {
  id: string
  project_id: string
  user_id: string
  role: ProjectRole
  invited_by: string | null
  created_at: string
  user: Pick<User, 'id' | 'email' | 'first_name' | 'last_name' | 'avatar_url'>
}

export interface CreateProjectRequest {
  name: string
  description?: string
  github_repo_url?: string
}

export interface UpdateProjectRequest {
  name?: string
  description?: string
  github_repo_url?: string
}

export interface InviteMemberRequest {
  email: string
  role: ProjectRole
}

// ─── API Key ──────────────────────────────────────────────────────────────────

export interface APIKey {
  id: string
  user_id: string
  name: string
  key_prefix: string
  last_used_at: string | null
  expires_at: string | null
  is_active: boolean
  scopes: string[]
  created_at: string
}

export interface CreateAPIKeyResponse {
  key: string
  api_key: APIKey
}

// ─── Audit Log ────────────────────────────────────────────────────────────────

export interface AuditLog {
  id: string
  user_id: string | null
  action: string
  resource_type: string | null
  resource_id: string | null
  metadata: Record<string, unknown>
  ip_address: string | null
  created_at: string
}
