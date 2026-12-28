CREATE TABLE IF NOT EXISTS logs (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        TEXT        NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS events (
    log_id      BIGINT      NOT NULL REFERENCES logs (id) ON DELETE CASCADE,
    seq         INTEGER     NOT NULL,  -- row number in the file, breaks ties between equal times
    case_id     TEXT        NOT NULL,
    activity    TEXT        NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    actor       TEXT,
    PRIMARY KEY (log_id, seq)
);

-- Every analysis walks the events of a case in time order.
CREATE INDEX IF NOT EXISTS events_case_order ON events (log_id, case_id, occurred_at, seq);
-- Policy rules look up single activities.
CREATE INDEX IF NOT EXISTS events_activity ON events (log_id, activity, case_id);
