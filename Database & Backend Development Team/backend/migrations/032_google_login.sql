
BEGIN;

CREATE TABLE pricematch.google_identities (
    google_subject text PRIMARY KEY,
    user_id uuid NOT NULL UNIQUE
        REFERENCES public.users(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE pricematch.google_login_challenges (
    challenge_hash text PRIMARY KEY,
    nonce_hash text NOT NULL,
    origin text NOT NULL,
    expires_at timestamptz NOT NULL
);

CREATE INDEX google_challenge_expiry_idx
ON pricematch.google_login_challenges(expires_at);

GRANT SELECT, INSERT
ON pricematch.google_identities
TO pricematch_backend;

GRANT SELECT, INSERT, DELETE
ON pricematch.google_login_challenges
TO pricematch_backend;

COMMIT;
