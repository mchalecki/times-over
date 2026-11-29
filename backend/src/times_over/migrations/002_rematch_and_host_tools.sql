ALTER TABLE rooms ADD COLUMN parent_room_id TEXT REFERENCES rooms(id) ON DELETE SET NULL;
ALTER TABLE rooms ADD COLUMN rematch_room_code TEXT;

CREATE INDEX IF NOT EXISTS idx_rooms_parent ON rooms(parent_room_id);
