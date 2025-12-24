# Database Schema

This document explains the Memos SQLite database structure and what each table contains.

## Core Tables

### `memo`
Stores the main notes/memos.

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | Unique memo identifier |
| `uid` | TEXT | Unique internal ID |
| `creator_id` | INTEGER | User who created the memo |
| `created_ts` | BIGINT | Creation timestamp (Unix seconds) |
| `updated_ts` | BIGINT | Last update timestamp |
| `row_status` | TEXT | Status (usually "NORMAL") |
| `content` | TEXT | Memo text content (Markdown) |
| `visibility` | TEXT | Access level (PRIVATE, PUBLIC, PROTECTED) |
| `payload` | TEXT | Additional metadata (JSON) |
| `pinned` | BOOLEAN | Whether memo is pinned |

**Example:**
```sql
SELECT id, content, created_ts, visibility FROM memo WHERE id = 1;
-- 1 | "Free Blue Team Cyber Security Training..." | 1713699444 | "PRIVATE"
```

### `resource`
Stores files attached to memos (images, videos, PDFs, etc.).

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | Unique resource identifier |
| `uid` | TEXT | Unique internal ID |
| `creator_id` | INTEGER | User who uploaded it |
| `created_ts` | BIGINT | Creation timestamp |
| `updated_ts` | BIGINT | Update timestamp |
| `filename` | TEXT | Original filename (e.g., "photo.jpg") |
| `blob` | BLOB | Binary file content |
| `type` | TEXT | MIME type (e.g., "image/jpeg") |
| `size` | BIGINT | File size in bytes |
| `memo_id` | INTEGER | ID of associated memo (NULL if orphaned) |
| `storage_type` | TEXT | Storage backend |
| `reference` | TEXT | Additional references |
| `payload` | TEXT | Metadata (JSON) |

**Example:**
```sql
SELECT id, filename, type, size, memo_id FROM resource WHERE memo_id = 8 LIMIT 1;
-- 1 | "file_0.jpg" | "image/jpeg" | 66322 | 8
```

### `user`
Stores user accounts.

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | User ID |
| `name` | TEXT | Display name |
| `email` | TEXT | Email address |
| `nickname` | TEXT | Nickname/username |
| `password_hash` | TEXT | Hashed password |
| `avatar_url` | TEXT | Profile picture URL |
| `role` | TEXT | Role (ADMIN, USER) |
| `created_ts` | BIGINT | Account creation time |

## Related Tables

### `memo_relation`
Links between memos (references, backlinks).

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | Relation ID |
| `memo_id` | INTEGER | First memo ID |
| `related_memo_id` | INTEGER | Second memo ID |
| `type` | TEXT | Relation type |

### `memo_organizer`
Tags and categories for organizing memos.

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | Organizer ID |
| `name` | TEXT | Tag/category name |
| `description` | TEXT | Optional description |
| `created_ts` | BIGINT | Creation time |

### `reaction`
Emoji reactions on memos.

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | Reaction ID |
| `memo_id` | INTEGER | Memo being reacted to |
| `creator_id` | INTEGER | User who reacted |
| `reaction_type` | TEXT | Emoji or reaction name |
| `created_ts` | BIGINT | Time of reaction |

## Configuration Tables

### `system_setting`
System-wide configuration.

| Column | Type | Description |
|--------|------|-------------|
| `name` | TEXT PRIMARY KEY | Setting name |
| `value` | TEXT | Setting value |

Examples: `host`, `timezone`, `max_upload_size`, etc.

### `user_setting`
Per-user preferences.

| Column | Type | Description |
|--------|------|-------------|
| `user_id` | INTEGER | User ID |
| `key` | TEXT | Setting key |
| `value` | TEXT | Setting value |

### `storage`
Storage quota and usage info.

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | Storage record ID |
| `creator_id` | INTEGER | User ID |
| `bytes_used` | BIGINT | Total bytes used |
| `bytes_max` | BIGINT | Quota limit |

## Activity & Audit

### `activity`
Log of user actions.

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | Activity ID |
| `creator_id` | INTEGER | User who performed action |
| `type` | TEXT | Action type (CREATE, UPDATE, DELETE) |
| `level` | TEXT | Severity level (INFO, WARN, ERROR) |
| `message` | TEXT | Activity description |
| `created_ts` | BIGINT | When it happened |

### `migration_history`
Database schema migration tracking.

| Column | Type | Description |
|--------|------|-------------|
| `version` | TEXT PRIMARY KEY | Migration version |
| `status` | TEXT | Status (PENDING, DONE) |
| `created_ts` | BIGINT | When migration ran |

## External Services

### `webhook`
Webhook configurations for integrations.

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | Webhook ID |
| `creator_id` | INTEGER | User who created it |
| `url` | TEXT | Webhook endpoint URL |
| `events` | TEXT | Which events trigger it |
| `created_ts` | BIGINT | Creation time |

### `idp`
Identity provider (OIDC/SAML) settings.

| Column | Type | Description |
|--------|------|-------------|
| `name` | TEXT PRIMARY KEY | IDP name |
| `type` | TEXT | Type (OIDC, SAML) |
| `config` | TEXT | JSON configuration |

### `inbox`
Inbox/notification system.

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | Message ID |
| `receiver_id` | INTEGER | Recipient user ID |
| `sender_id` | INTEGER | Sender user ID |
| `type` | TEXT | Message type |
| `status` | TEXT | Read/unread status |
| `created_ts` | BIGINT | When received |

## Typical Queries

### Count memos by visibility
```sql
SELECT visibility, COUNT(*) as count
FROM memo
GROUP BY visibility;
```

### Find memos with images
```sql
SELECT m.id, m.content, COUNT(r.id) as file_count
FROM memo m
LEFT JOIN resource r ON m.id = r.memo_id
WHERE r.type LIKE 'image/%'
GROUP BY m.id
ORDER BY file_count DESC;
```

### Total storage used
```sql
SELECT ROUND(SUM(size) / (1024*1024*1024), 2) as gb_used
FROM resource
WHERE blob IS NOT NULL;
```

### Recently updated memos
```sql
SELECT id, content, updated_ts
FROM memo
ORDER BY updated_ts DESC
LIMIT 10;
```

### Memos per user
```sql
SELECT creator_id, COUNT(*) as memo_count
FROM memo
GROUP BY creator_id
ORDER BY memo_count DESC;
```

## Statistics

For the sample database:
- **Memos**: 1,492
- **Resources**: 877 (images, videos, PDFs)
- **Users**: 1
- **Storage**: ~0.3 GB
- **File types**: JPEG (830), MP4 (24), PNG (8), others (15)

---

For more info, see [DEVELOPMENT.md](./DEVELOPMENT.md) or the main [README.md](../README.md).
