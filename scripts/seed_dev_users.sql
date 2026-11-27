\getenv user_password_hash DEV_USER_PASSWORD_HASH
\getenv admin_password_hash DEV_ADMIN_PASSWORD_HASH

INSERT INTO users (name, username, password_hash, role)
VALUES
    ('Test User', 'test_user', :'user_password_hash', 'user'),
    ('Test Admin', 'test_admin', :'admin_password_hash', 'admin')
ON CONFLICT (username) DO NOTHING
RETURNING user_id, username, role;
