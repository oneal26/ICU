## ICU - Infrastructure Compliance Utility (File Activity Monitor Tool) — Business Requirements

---

### Agent (Location Server)

1. The agent shall monitor one or more configured NFS export paths for file system events
2. Monitored event types shall include: file/directory create, modify, delete, move/rename, and attribute change
3. The agent shall capture the following per event: timestamp, event type, full path, filename, file size, and owning UID/GID
4. Where possible (via `fanotify` or process inspection), the agent shall attempt to record the source PID and process name that triggered the event
5. The agent shall support monitoring multiple export paths simultaneously, each with independent configuration
6. The agent shall tag every event with its location identifier and volume/export path identifier
7. The agent shall buffer events locally if the central collector is unreachable, and flush the buffer upon reconnection
8. The local buffer shall have a configurable size/age cap to prevent unbounded disk usage
9. The agent shall batch events before transmission to the collector rather than sending one-by-one
10. The agent shall be configurable to exclude paths or filename patterns from monitoring (e.g. temp files, hidden files, specific subdirectories)
11. The agent shall run as a background service (e.g. systemd unit) and recover automatically from crashes

---

### NFS Monitoring Strategies

The agent is designed for teams whose applications rely on NFS volumes. Standard inotify-based monitoring has known limitations on NFS. The following strategies shall be considered and supported.

#### Limitations of inotify on NFS
- inotify only detects changes made through the local kernel; changes made by other NFS clients or directly on the server may not trigger events
- Process-level metadata (PID, process name) is unavailable for remote operations
- Some metadata/attribute changes may not reliably propagate over NFS

#### Monitoring Approach Comparison

| Strategy | Catches Remote Events | PID/Process Info | Latency | Complexity |
|---|---|---|---|---|
| `PollingObserver` | Yes | No | Higher | Low |
| `fanotify` | Yes (server-side) | Yes | Low | Medium |
| Server-side agent | Yes | Yes (with fanotify) | Low | Medium |
| NFS audit logs | Yes | Partial | Varies | Medium |
| Hybrid (inotify + polling) | Yes | No | Mixed | Low-Medium |

#### NFS-Specific Requirements

33. The agent shall support a `PollingObserver` mode as an alternative to inotify, configurable via the agent config, to reliably detect changes on NFS-mounted volumes including remote changes
34. The agent should support a hybrid mode combining inotify (for low-latency local events) with periodic polling to catch remote NFS changes
35. The agent should support `fanotify` as an optional backend for filesystem-level monitoring, enabling capture of source PID and process name (requires `CAP_SYS_ADMIN` or root)
36. The system should support deployment of the agent directly on the NFS server for full visibility into all client operations
37. The agent should be capable of parsing NFS server audit logs (e.g. `auditd`/`nfsd`) as a supplementary event source
38. For each event, the agent shall enrich event data via `os.stat()` to capture file size, UID/GID, and timestamps where the monitoring backend does not provide them natively

---

### Central Collector

12. The collector shall expose an endpoint that accepts event batches from agents over the network
13. The collector shall authenticate incoming agent connections (e.g. shared token or mTLS)
14. The collector shall normalize and deduplicate events before persistence
15. All events shall be persisted to a central database with queryable indexes on: timestamp, location, path, event type, and user (UID)
16. The collector shall enforce a configurable data retention policy, purging records older than the defined window

---

### Alerting

17. The system shall support configurable alert rules based on: event type, path pattern, location, and UID/GID
18. Example built-in rules: mass deletion detected, file written outside expected hours, activity from unexpected UID
19. Alerts shall fire only on rule match — not on every event
20. Alert channels shall include at minimum: webhook and email
21. Alerts shall include sufficient context for triage: location, path, event type, timestamp, user

---

### Query & Reporting

22. The system shall expose an API to query the event log by: time range, location, path prefix, event type, and user
23. The system shall be able to produce an activity report for a given user, path, or time window on demand
24. Reports shall be exportable (CSV at minimum)

---

### Configuration

25. Agent configuration (paths to watch, exclusions, collector address, batch size, buffer limits) shall be defined in a config file (YAML or TOML)
26. Collector configuration (auth tokens, retention policy, alert rules, database connection) shall be defined separately from agent config
27. Secrets (tokens, SMTP credentials, webhook URLs) shall never be co-located with general config and shall support environment variable injection
28. The agent shall support configuration reload without full restart

---

### Security & Operational

29. The agent process shall run with the minimum privileges required to read the monitored paths — not as root unless unavoidable
30. All agent-to-collector communication shall be encrypted in transit
31. The system shall log its own operational events (startup, config load, buffer flush, errors) separately from the file activity event log
32. The system shall expose a health check endpoint on both agent and collector to confirm liveness and connectivity



———

## ICU — Design Starting Point

---

### 1. Define Your Repository Structure First

```
icu/
├── agent/                  # Runs on each location server
│   ├── config.py           # Config loading & validation
│   ├── monitor.py          # inotify / polling / fanotify event logic
│   ├── enricher.py         # Adds PID, UID, metadata to raw events
│   ├── buffer.py           # Local event buffer (disk-backed)
│   ├── shipper.py          # Batches & sends events to collector
│   └── main.py             # Entry point, wires everything together
│
├── collector/              # Runs on central server
│   ├── config.py
│   ├── api.py              # HTTP endpoint that receives agent batches
│   ├── normalizer.py       # Dedup + normalize incoming events
│   ├── store.py            # Database writes
│   ├── alerter.py          # Rule evaluation & alert dispatch
│   └── main.py
│
├── shared/                 # Code used by both
│   ├── models.py           # Event schema / dataclasses
│   ├── auth.py             # Token validation logic
│   └── logging.py          # Operational log setup
│
├── config/
│   ├── agent.example.yaml
│   └── collector.example.yaml
│
└── systemd/
    ├── icu-agent.service
    └── icu-collector.service
```

---

### 2. Define Your Event Schema Before Writing Any Logic

Everything flows from this. Define it in `shared/models.py` first as a dataclass or Pydantic model:

```
FileEvent:
  - id              (UUID, generated at agent)
  - location_id     (str, from agent config)
  - volume_id       (str, which export path)
  - timestamp       (ISO8601 UTC)
  - event_type      (enum: CREATE, MODIFY, DELETE, MOVE, ATTRIB)
  - path            (str, full path)
  - filename        (str)
  - size_bytes      (int | None)
  - uid             (int | None)
  - gid             (int | None)
  - pid             (int | None)
  - process_name    (str | None)
  - moved_to_path   (str | None)   # only for MOVE events
```

Getting this right early prevents painful schema migrations later.

---

### 3. Choose & Lock Your Technology Stack

| Concern | Choice | Why |
|---|---|---|
| FS watching | `watchdog` (`Observer` or `PollingObserver`) | Pythonic inotify/polling wrapper; `PollingObserver` for reliable NFS support |
| Event enrichment | `psutil` + proc | PID → process name, UID lookup |
| Local buffer | `sqlite3` (stdlib) | Simple, disk-backed, no extra deps |
| Agent → Collector transport | `httpx` | Modern async HTTP client |
| Collector API | `FastAPI` | Clean, async, auto-validates with Pydantic |
| Database | `SQLite` to start, `PostgreSQL` when ready | Start simple, migrate later |
| Config files | `TOML` (`tomllib` is stdlib in 3.11+) | Clean syntax, stdlib support |
| Scheduling / lifecycle | `asyncio` | Ties everything together |
| Auth | Shared bearer token to start | Simple, upgrade to mTLS later |

---

### 4. Build in This Order

**Phase 1 — Agent core (no network yet)**
1. Config loading (`agent.yaml` → dataclass)
2. `monitor.py` — get raw file system events printing to stdout; use `PollingObserver` for NFS paths
3. `enricher.py` — attach UID, GID, PID/process name to each event via `os.stat()` and `psutil`
4. `buffer.py` — persist enriched events to local SQLite

**Phase 2 — Collector core (accept & store)**
5. Define the database schema (`store.py`)
6. `api.py` — single POST endpoint that accepts a batch of `FileEvent`s, validates auth header
7. `normalizer.py` — dedup logic before insert

**Phase 3 — Wire agent to collector**
8. `shipper.py` — reads from local buffer, POSTs batches, marks sent records
9. Retry / reconnect logic in shipper

**Phase 4 — Alerting**
10. `alerter.py` — rule engine reading from the database, dispatching webhooks/email

**Phase 5 — Operational hardening**
11. systemd unit files
12. Config reload without restart
13. Health check endpoints
14. Retention purge job

---