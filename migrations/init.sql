            -- IntraCorp Portal initial schema
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(80) UNIQUE NOT NULL,
                email VARCHAR(120) UNIQUE NOT NULL,
                password_hash VARCHAR(128) NOT NULL,
                role VARCHAR(20) DEFAULT 'user',
                department VARCHAR(50),
                is_active BOOLEAN DEFAULT TRUE
            );

            CREATE TABLE IF NOT EXISTS notes (
                id SERIAL PRIMARY KEY,
                title VARCHAR(200) NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id INTEGER REFERENCES users(id),
                is_shared BOOLEAN DEFAULT FALSE,
                shared_with TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS messages (
                id SERIAL PRIMARY KEY,
                sender_id INTEGER REFERENCES users(id),
                recipient_id INTEGER REFERENCES users(id),
                subject VARCHAR(200),
                body TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_read BOOLEAN DEFAULT FALSE
            );

            CREATE TABLE IF NOT EXISTS documents (
                id SERIAL PRIMARY KEY,
                filename VARCHAR(255) NOT NULL,
                filepath VARCHAR(500) NOT NULL,
                content_type VARCHAR(100),
                file_size INTEGER,
                user_id INTEGER REFERENCES users(id),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                description TEXT DEFAULT ''
            );

            -- Seed admin user (password: admin123, MD5 hashed)
            INSERT INTO users (username, email, password_hash, role, department)
            VALUES ('admin', 'admin@intracorp.local', '0192023a7bbd73250516f069df18b500', 'admin', 'IT')
            ON CONFLICT (username) DO NOTHING;

            -- Seed regular users
            INSERT INTO users (username, email, password_hash, role, department)
            VALUES ('jsmith', 'jsmith@intracorp.local', '5f4dcc3b5aa765d61d8327deb882cf99', 'user', 'Engineering')
            ON CONFLICT (username) DO NOTHING;

            INSERT INTO users (username, email, password_hash, role, department)
            VALUES ('mjones', 'mjones@intracorp.local', 'e99a18c428cb38d5f260853678922e03', 'manager', 'HR')
            ON CONFLICT (username) DO NOTHING;

            -- Seed notes
            INSERT INTO notes (title, content, user_id, is_shared)
            VALUES ('Q4 Planning', 'Budget allocations for next quarter. See attached spreadsheet.', 1, FALSE);

            INSERT INTO notes (title, content, user_id, is_shared)
            VALUES ('Team Meeting Notes', 'Discussed sprint velocity and upcoming deadlines.', 2, TRUE);

            INSERT INTO notes (title, content, user_id, is_shared, shared_with)
            VALUES ('API Keys', 'Production API key: sk-prod-9f8g7h6j5k4l3m2n1
Staging: sk-stg-1a2b3c4d5e6f7g8h', 1, FALSE, '');
