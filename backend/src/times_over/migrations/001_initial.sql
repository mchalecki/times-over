CREATE TABLE IF NOT EXISTS rooms (
    id TEXT PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    phase TEXT NOT NULL CHECK (phase IN ('LOBBY', 'TEAMS', 'PLAYING', 'ROUND_SUMMARY', 'FINISHED')),
    host_player_id TEXT,
    settings_json TEXT NOT NULL,
    current_round INTEGER NOT NULL DEFAULT 1,
    active_team_index INTEGER NOT NULL DEFAULT 0,
    active_turn_id TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS teams (
    id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    UNIQUE(room_id, position)
);

CREATE TABLE IF NOT EXISTS players (
    id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    display_name TEXT NOT NULL,
    token_hash TEXT NOT NULL,
    team_id TEXT REFERENCES teams(id) ON DELETE SET NULL,
    is_host INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL,
    last_seen_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS entries (
    id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    author_player_id TEXT REFERENCES players(id) ON DELETE SET NULL,
    text TEXT NOT NULL,
    normalized_text TEXT NOT NULL,
    removed_as_duplicate INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS turns (
    id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    round_number INTEGER NOT NULL,
    turn_number INTEGER NOT NULL,
    team_id TEXT NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
    presenter_player_id TEXT REFERENCES players(id) ON DELETE SET NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'SUMMARY', 'COMPLETED')),
    duration_ms INTEGER NOT NULL,
    penalty_ms INTEGER NOT NULL DEFAULT 0,
    started_at INTEGER NOT NULL,
    ends_at INTEGER NOT NULL,
    ended_at INTEGER,
    ended_reason TEXT CHECK (ended_reason IN ('TIMEOUT', 'DECK_EMPTY', 'MANUAL'))
);

CREATE TABLE IF NOT EXISTS turn_events (
    id TEXT PRIMARY KEY,
    turn_id TEXT NOT NULL REFERENCES turns(id) ON DELETE CASCADE,
    room_id TEXT NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    round_number INTEGER NOT NULL,
    entry_id TEXT NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
    sequence_index INTEGER NOT NULL,
    initial_outcome TEXT CHECK (initial_outcome IN ('GUESSED', 'SKIPPED', 'TIMEOUT')),
    final_outcome TEXT CHECK (final_outcome IN ('GUESSED', 'SKIPPED', 'TIMEOUT')),
    was_corrected INTEGER NOT NULL DEFAULT 0,
    shown_at INTEGER NOT NULL,
    resolved_at INTEGER,
    duration_ms INTEGER
);

CREATE TABLE IF NOT EXISTS turn_corrections (
    id TEXT PRIMARY KEY,
    turn_event_id TEXT NOT NULL REFERENCES turn_events(id) ON DELETE CASCADE,
    changed_by_player_id TEXT REFERENCES players(id) ON DELETE SET NULL,
    previous_outcome TEXT NOT NULL,
    new_outcome TEXT NOT NULL,
    created_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_rooms_code ON rooms(code);
CREATE INDEX IF NOT EXISTS idx_teams_room_pos ON teams(room_id, position);
CREATE INDEX IF NOT EXISTS idx_players_room ON players(room_id);
CREATE INDEX IF NOT EXISTS idx_players_room_token ON players(room_id, token_hash);
CREATE INDEX IF NOT EXISTS idx_entries_room_active ON entries(room_id, removed_as_duplicate);
CREATE INDEX IF NOT EXISTS idx_entries_room_norm ON entries(room_id, normalized_text);
CREATE INDEX IF NOT EXISTS idx_turns_room_round ON turns(room_id, round_number, turn_number);
CREATE INDEX IF NOT EXISTS idx_turn_events_turn ON turn_events(turn_id, sequence_index);
CREATE INDEX IF NOT EXISTS idx_turn_events_room_round ON turn_events(room_id, round_number, final_outcome);
CREATE INDEX IF NOT EXISTS idx_turn_events_entry ON turn_events(entry_id);
CREATE INDEX IF NOT EXISTS idx_turn_corrections_event ON turn_corrections(turn_event_id);
