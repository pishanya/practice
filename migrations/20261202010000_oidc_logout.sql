-- migrate:up
-- Old sessions have neither the provider session ID nor the original ID token.
DELETE FROM browser_sessions;
ALTER TABLE browser_sessions
    DROP COLUMN refresh_ciphertext,
    DROP COLUMN access_until,
    ADD COLUMN sid text,
    ADD COLUMN id_token_ciphertext bytea NOT NULL,
    ADD COLUMN logout_state_hash bytea;
CREATE INDEX ON browser_sessions (sid);
CREATE INDEX ON browser_sessions (user_id);

CREATE TABLE received_logouts (
    issuer text NOT NULL,
    jti text NOT NULL,
    matched boolean NOT NULL DEFAULT false,
    expires_at timestamptz NOT NULL,
    PRIMARY KEY (issuer, jti)
);
CREATE INDEX ON received_logouts (expires_at);

-- migrate:down
DELETE FROM browser_sessions;
DROP TABLE received_logouts;
DROP INDEX browser_sessions_sid_idx, browser_sessions_user_id_idx;
ALTER TABLE browser_sessions
    DROP COLUMN sid,
    DROP COLUMN id_token_ciphertext,
    DROP COLUMN logout_state_hash,
    ADD COLUMN refresh_ciphertext bytea NOT NULL,
    ADD COLUMN access_until timestamptz NOT NULL;
