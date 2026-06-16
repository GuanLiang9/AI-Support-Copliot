# 06 — Authentication Workflow

Authentication uses the **OAuth2 password flow** with **JWT** access tokens. Passwords are
hashed with bcrypt; tokens carry role claims for stateless authorization.

## Login & token issuance
```mermaid
sequenceDiagram
    participant FE as Streamlit
    participant API as POST /auth/login
    participant SVC as AuthService
    participant DB as Postgres

    FE->>API: username(email) + password (form-encoded)
    API->>SVC: authenticate(email, password)
    SVC->>DB: get_by_email(email)
    DB-->>SVC: user (or none)
    SVC->>SVC: verify_password(bcrypt)
    alt valid & active
        SVC-->>API: create_access_token(sub, role, email)
        API-->>FE: 200 { access_token }
        Note over API,DB: AuditService.record(action="login")
    else invalid
        SVC-->>API: AuthenticationError
        API-->>FE: 401 { error }
    end
```

## Authenticated request & RBAC
```mermaid
sequenceDiagram
    participant FE as Streamlit
    participant API as Protected endpoint
    participant DEP as deps.get_current_user
    participant DB as Postgres

    FE->>API: request + Authorization: Bearer <jwt>
    API->>DEP: decode_access_token(jwt)
    alt invalid/expired
        DEP-->>FE: 401
    else valid
        DEP->>DB: load user by sub claim
        DB-->>DEP: user
        alt user missing/disabled
            DEP-->>FE: 401
        else admin route & role != admin
            DEP-->>FE: 403 (require_admin)
        else authorized
            DEP-->>API: User
            API-->>FE: 200
        end
    end
```

## Token structure
The JWT payload contains:
```json
{ "sub": "<user-uuid>", "role": "admin", "email": "user@co.com", "iat": ..., "exp": ... }
```
- Signed with **HS256** using `JWT_SECRET_KEY`.
- Expiry from `ACCESS_TOKEN_EXPIRE_MINUTES` (default 8h).
- `role`/`email` are convenience claims; the role is re-validated against the DB user on each
  request (so deactivating or demoting a user takes effect immediately for new requests).

## Components
| Concern | Implementation |
|---------|----------------|
| Password hashing | `core/security.hash_password` / `verify_password` (passlib + bcrypt) |
| Token create/decode | `core/security.create_access_token` / `decode_access_token` (python-jose) |
| OAuth2 scheme | `OAuth2PasswordBearer` in `api/deps.py` |
| Current user | `get_current_user` dependency |
| Admin guard | `require_admin` dependency (`AdminUser` annotation) |
| Seed admin | `db/init_db._seed_admin` (created on first startup) |

## Security notes
- Login verifies the password **even when the user doesn't exist** (constant-ish work) to
  reduce account-enumeration timing signals.
- Disabled accounts (`is_active = false`) cannot authenticate and are rejected on each request.
- **Change the seed admin password immediately** after first launch, and set a strong
  `JWT_SECRET_KEY` (`openssl rand -hex 32`).
- Roadmap: refresh tokens, token revocation list, and SSO (OIDC).
