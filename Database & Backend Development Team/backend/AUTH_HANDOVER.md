# PriceMatch - Authentication and Retailer Branding

## Deployment

Branch: fatima/branding-auth
Base branch: backend/shared-db-schema

Install the updated requirements.txt before restarting.

Keep both environment flags disabled initially:

PRICEMATCH_AUTH_ENABLED=0
PRICEMATCH_REGISTRATION_ENABLED=0

Enable authentication only after HTTPS, database
permissions, shared authentication compatibility
and production configuration are verified.

Registration requires a separate decision about
email verification and account ownership.

## Retailer logos

Retailer responses include logo_url.
Product offers include retailer.logo_url.

Render the retailer name as fallback when the
logo URL is null.

Database table: pricematch.retailer_branding

72 approved retailer logos are populated.
11 retailers still require verified logos.

## Authentication API

POST /api/v1/auth/register
Fields: email, password, email_opt_in (optional)
Password length: 15-128 characters

POST /api/v1/auth/login
Fields: email, password
Returns: access_token, token_type, expires_at, user

GET /api/v1/auth/me
Header: Authorization: Bearer TOKEN

POST /api/v1/auth/logout
Header: Authorization: Bearer TOKEN

Sessions expire after 24 hours.
Passwords are hashed using Argon2id.
Session tokens are stored as namespaced hashes.

Favorites and alerts now require authenticated
requests. Existing user_id parameters must match
the authenticated user ID.

Keep tokens out of URLs and logs.

## Database

Authentication uses public.users and public.sessions.

Shared-table write permissions must be authorized
by their owner.

Do not grant application write permissions until
the protected backend is deployed and verified.

## Limitations

Email verification and password recovery are not
implemented.

Authentication rate limiting is process-local.
Production proxy configuration and rate limiting
must be reviewed before public activation.

Price alert email delivery is not implemented.

## Testing

TEST_DATABASE_URL=sqlite:// python -m pytest -q
