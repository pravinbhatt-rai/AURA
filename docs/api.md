# Aura API Reference

**Base URL**: `http://localhost:8000` (development)  
**API Version**: `/api/v1`  
**Format**: JSON  
**Auth**: Bearer token (JWT)

---

## Authentication

Aura uses JWT-based authentication with refresh token rotation.

### Token Lifecycle

```
1. Register/Login → receive access_token + refresh_token
2. Include access_token in Authorization header for all requests
3. When access_token expires (15 min) → use refresh_token to get new pair
4. On logout → refresh_token is revoked
```

### Authorization Header

```http
Authorization: Bearer <access_token>
```

---

## Standard Response Format

### Success

```json
{
  "success": true,
  "data": { ... }
}
```

### Paginated

```json
{
  "success": true,
  "data": {
    "items": [...],
    "total": 100,
    "page": 1,
    "size": 20,
    "pages": 5,
    "has_next": true,
    "has_prev": false
  }
}
```

### Error

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid input data",
    "detail": {
      "email": ["Invalid email format"]
    }
  }
}
```

### Error Codes

| Code | HTTP | Description |
|------|------|-------------|
| `VALIDATION_ERROR` | 422 | Request validation failed |
| `UNAUTHORIZED` | 401 | Missing or invalid token |
| `FORBIDDEN` | 403 | Insufficient permissions |
| `NOT_FOUND` | 404 | Resource not found |
| `CONFLICT` | 409 | Resource already exists |
| `RATE_LIMIT_EXCEEDED` | 429 | Too many requests |
| `INTERNAL_ERROR` | 500 | Server error |

---

## Authentication Endpoints

### Register

```http
POST /api/v1/auth/register
```

**Rate limit**: 10/minute

**Request**:
```json
{
  "email": "user@example.com",
  "password": "Str0ng!Pass",
  "first_name": "Jane",
  "last_name": "Doe"
}
```

Password requirements: min 8 chars, uppercase letter, number, special character.

**Response** `201`:
```json
{
  "success": true,
  "data": {
    "access_token": "eyJ...",
    "refresh_token": "eyJ...",
    "token_type": "bearer",
    "expires_in": 900
  }
}
```

---

### Login

```http
POST /api/v1/auth/login
```

**Rate limit**: 5/minute

**Request**:
```json
{
  "email": "user@example.com",
  "password": "Str0ng!Pass"
}
```

**Response** `200`: Same as register response.

---

### Logout

```http
POST /api/v1/auth/logout
Authorization: Bearer <access_token>
```

**Request**:
```json
{
  "refresh_token": "eyJ..."
}
```

**Response** `204`: No content.

---

### Refresh Token

```http
POST /api/v1/auth/refresh
```

**Request**:
```json
{
  "refresh_token": "eyJ..."
}
```

**Response** `200`: New `access_token` + `refresh_token` pair. Old refresh token is revoked.

---

### Forgot Password

```http
POST /api/v1/auth/forgot-password
```

**Rate limit**: 3/minute

**Request**:
```json
{ "email": "user@example.com" }
```

**Response** `200`:
```json
{
  "success": true,
  "data": { "message": "If this email exists, a reset link has been sent." }
}
```

Note: Always returns success to prevent email enumeration.

---

### Reset Password

```http
POST /api/v1/auth/reset-password
```

**Request**:
```json
{
  "token": "<reset_token_from_email>",
  "new_password": "NewStr0ng!Pass"
}
```

**Response** `200`:
```json
{
  "success": true,
  "data": { "message": "Password reset successfully." }
}
```

---

### Verify Email

```http
POST /api/v1/auth/verify-email
```

**Request**:
```json
{ "token": "<verification_token_from_email>" }
```

**Response** `200`.

---

### Change Password

```http
POST /api/v1/auth/change-password
Authorization: Bearer <access_token>
```

**Request**:
```json
{
  "current_password": "OldPass123!",
  "new_password": "NewPass456!"
}
```

**Response** `200`.

---

## User Endpoints

### Get Current User

```http
GET /api/v1/users/me
Authorization: Bearer <access_token>
```

**Response** `200`:
```json
{
  "success": true,
  "data": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "user@example.com",
    "first_name": "Jane",
    "last_name": "Doe",
    "avatar_url": null,
    "is_active": true,
    "is_verified": true,
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

---

### Update Current User

```http
PATCH /api/v1/users/me
Authorization: Bearer <access_token>
```

**Request** (all fields optional):
```json
{
  "first_name": "Jane",
  "last_name": "Smith",
  "avatar_url": "https://example.com/avatar.jpg"
}
```

**Response** `200`: Updated `UserResponse`.

---

### Delete Account

```http
DELETE /api/v1/users/me
Authorization: Bearer <access_token>
```

**Request**:
```json
{ "password": "current_password" }
```

**Response** `204`.

---

### List API Keys

```http
GET /api/v1/users/me/api-keys
Authorization: Bearer <access_token>
```

**Response** `200`:
```json
{
  "success": true,
  "data": [
    {
      "id": "...",
      "name": "CI/CD Key",
      "key_prefix": "aura_sk_",
      "last_used_at": "2024-01-20T09:00:00Z",
      "expires_at": null,
      "is_active": true,
      "created_at": "2024-01-15T10:00:00Z"
    }
  ]
}
```

---

### Create API Key

```http
POST /api/v1/users/me/api-keys
Authorization: Bearer <access_token>
```

**Request**:
```json
{ "name": "My CI/CD Key" }
```

**Response** `201`:
```json
{
  "success": true,
  "data": {
    "key": "aura_sk_abc123...",
    "api_key": { ... }
  }
}
```

⚠️ The full key is returned **only once**. Store it immediately.

---

### Revoke API Key

```http
DELETE /api/v1/users/me/api-keys/{key_id}
Authorization: Bearer <access_token>
```

**Response** `204`.

---

## Project Endpoints

### Create Project

```http
POST /api/v1/projects
Authorization: Bearer <access_token>
```

**Request**:
```json
{
  "name": "My Agent Project",
  "description": "An AI agent for customer support",
  "github_repo_url": "https://github.com/user/repo"
}
```

**Response** `201`:
```json
{
  "success": true,
  "data": {
    "id": "...",
    "owner_id": "...",
    "name": "My Agent Project",
    "description": "An AI agent for customer support",
    "status": "active",
    "github_repo_url": "https://github.com/user/repo",
    "is_public": false,
    "member_count": 1,
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

---

### List Projects

```http
GET /api/v1/projects?page=1&size=20&status=active
Authorization: Bearer <access_token>
```

**Query Parameters**:

| Param | Type | Description |
|-------|------|-------------|
| `page` | int | Page number (default: 1) |
| `size` | int | Items per page (default: 20, max: 100) |
| `status` | string | Filter: `active\|archived` |

**Response** `200`: Paginated `ProjectListItem` list.

---

### Get Project

```http
GET /api/v1/projects/{project_id}
Authorization: Bearer <access_token>
```

**Response** `200`: Full `ProjectResponse`.

---

### Update Project

```http
PATCH /api/v1/projects/{project_id}
Authorization: Bearer <access_token>
```

Requires `owner` or `admin` role.

**Request** (all fields optional):
```json
{
  "name": "Updated Name",
  "description": "Updated description"
}
```

**Response** `200`: Updated `ProjectResponse`.

---

### Delete Project

```http
DELETE /api/v1/projects/{project_id}
Authorization: Bearer <access_token>
```

Requires `owner` role. Soft delete — sets `status = deleted`.

**Response** `204`.

---

### Archive Project

```http
POST /api/v1/projects/{project_id}/archive
Authorization: Bearer <access_token>
```

Requires `owner` role.

**Response** `200`: Updated `ProjectResponse` with `status = archived`.

---

### List Project Members

```http
GET /api/v1/projects/{project_id}/members
Authorization: Bearer <access_token>
```

**Response** `200`:
```json
{
  "success": true,
  "data": [
    {
      "id": "...",
      "user_id": "...",
      "role": "owner",
      "created_at": "...",
      "user": {
        "id": "...",
        "email": "owner@example.com",
        "first_name": "Jane",
        "last_name": "Doe",
        "avatar_url": null
      }
    }
  ]
}
```

---

### Invite Member

```http
POST /api/v1/projects/{project_id}/members
Authorization: Bearer <access_token>
```

Requires `owner` or `admin` role.

**Request**:
```json
{
  "email": "colleague@example.com",
  "role": "member"
}
```

**Roles**: `admin | member | viewer`

**Response** `201`: `ProjectMemberResponse`.

---

### Update Member Role

```http
PATCH /api/v1/projects/{project_id}/members/{user_id}
Authorization: Bearer <access_token>
```

Requires `owner` role.

**Request**:
```json
{ "role": "admin" }
```

**Response** `200`: Updated `ProjectMemberResponse`.

---

### Remove Member

```http
DELETE /api/v1/projects/{project_id}/members/{user_id}
Authorization: Bearer <access_token>
```

Requires `owner` or `admin` role. Cannot remove the last owner.

**Response** `204`.

---

## Health Endpoints

### Full Health Check

```http
GET /api/v1/health
```

**Response** `200`:
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "timestamp": "2024-01-15T10:30:00Z",
  "services": {
    "database": "healthy",
    "redis": "healthy"
  }
}
```

---

### Liveness Probe

```http
GET /api/v1/health/live
```

Returns `200` if the process is running.

---

### Readiness Probe

```http
GET /api/v1/health/ready
```

Returns `200` if database + redis connections are established. Returns `503` otherwise.

---

## Rate Limiting

Rate limits are enforced per IP address using Redis.

| Endpoint | Limit |
|----------|-------|
| `POST /auth/register` | 10 / minute |
| `POST /auth/login` | 5 / minute |
| `POST /auth/forgot-password` | 3 / minute |
| All other endpoints | 100 / minute |

Rate limit headers in response:
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1705315800
Retry-After: 30  (only on 429)
```

---

## Versioning

The API is versioned via URL prefix (`/api/v1`). Breaking changes will increment the version. Non-breaking additions are made in the current version.
