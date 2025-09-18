PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  is_verified INTEGER NOT NULL DEFAULT 0,
  display_name TEXT UNIQUE,      
  first_name TEXT,               
  last_name TEXT,                
  birth_year INTEGER,            
  consent_ts DATETIME,           
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS profiles (
  user_id INTEGER PRIMARY KEY,
  height_cm INTEGER NOT NULL,
  weight_kg REAL NOT NULL,
  mobility_mode TEXT NOT NULL,
  level TEXT NOT NULL,
  goals_json TEXT NOT NULL,
  shoulder_pain INTEGER NOT NULL,
  bmi REAL NOT NULL,
  session_target_minutes INTEGER NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
