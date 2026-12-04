"""
Self-Learning Brain Memory & Approval Queue Layer:
- Local SQLite (brain_data/brain_memory.db) + automatic Supabase REST sync when configured.
- Tracks watched creators, viral outliers, trained playbooks, AND scheduled_posts with versioned revision history.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "brain_data"
DB_PATH = DATA_DIR / "brain_memory.db"
IST = timezone(timedelta(hours=5, minutes=30))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ist_now() -> datetime:
    return datetime.now(IST)


class BrainMemory:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.sb_url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
        self.sb_key = (
            (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
            or (os.getenv("SUPABASE_KEY") or "").strip()
        )
        self._init_db()
        if self.cloud_enabled:
            self.sync_from_cloud()

    @property
    def cloud_enabled(self) -> bool:
        return bool(self.sb_url and self.sb_key)

    def _conn(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path))
        con.row_factory = sqlite3.Row
        return con

    def _init_db(self) -> None:
        with self._conn() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS watchlist_channels (
                    handle TEXT PRIMARY KEY,
                    channel_id TEXT,
                    niche TEXT NOT NULL,
                    display_name TEXT,
                    median_views INTEGER DEFAULT 0,
                    last_scanned_at TEXT
                );
                CREATE TABLE IF NOT EXISTS viral_outliers (
                    video_id TEXT PRIMARY KEY,
                    channel_handle TEXT NOT NULL,
                    niche TEXT NOT NULL,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL,
                    published_at TEXT,
                    views INTEGER DEFAULT 0,
                    median_views INTEGER DEFAULT 0,
                    outlier_score REAL DEFAULT 1.0,
                    views_per_hour REAL DEFAULT 0.0,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS niche_playbooks (
                    niche TEXT PRIMARY KEY,
                    winning_hooks_json TEXT DEFAULT '[]',
                    viral_angles_json TEXT DEFAULT '[]',
                    recommended_style TEXT DEFAULT 'aevy_doc',
                    avoid_patterns_json TEXT DEFAULT '[]',
                    top_ideas_json TEXT DEFAULT '[]',
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS scheduled_posts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    niche TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    style TEXT DEFAULT 'aevy_doc',
                    mode TEXT DEFAULT 'scheduled',
                    scheduled_for_ist TEXT NOT NULL,
                    video_path TEXT DEFAULT '',
                    script_json TEXT DEFAULT '{}',
                    feedback_log_json TEXT DEFAULT '[]',
                    version INTEGER DEFAULT 1,
                    status TEXT DEFAULT 'pending_approval',
                    tg_message_id INTEGER DEFAULT 0,
                    reminder_sent INTEGER DEFAULT 0,
                    created_at TEXT,
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS produced_videos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    niche TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    style TEXT,
                    video_path TEXT,
                    status TEXT DEFAULT 'rendered',
                    created_at TEXT
                );
                """
            )

    def _sb_headers(self, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        h: Dict[str, str] = {
            "apikey": self.sb_key,
            "Content-Type": "application/json",
        }
        if self.sb_key.startswith("eyJ"):
            h["Authorization"] = f"Bearer {self.sb_key}"
        if extra:
            h.update(extra)
        return h

    def _sb_upsert(self, table: str, rows: List[Dict[str, Any]], on_conflict: str) -> bool:
        if not self.cloud_enabled or not rows:
            return False
        try:
            url = f"{self.sb_url}/rest/v1/{table}?on_conflict={on_conflict}"
            headers = self._sb_headers({"Prefer": "resolution=merge-duplicates,return=minimal"})
            with httpx.Client(timeout=15.0) as client:
                r = client.post(url, headers=headers, json=rows)
            if r.status_code not in (200, 201, 204):
                print(f"[Brain-Cloud WARN] Supabase {table} HTTP {r.status_code}: {r.text[:140]}")
                return False
            return True
        except Exception as exc:
            print(f"[Brain-Cloud WARN] Supabase {table} sync skipped: {exc}")
            return False

    def _sb_select(self, table: str, limit: int = 200) -> List[Dict[str, Any]]:
        if not self.cloud_enabled:
            return []
        try:
            url = f"{self.sb_url}/rest/v1/{table}?select=*&limit={limit}"
            with httpx.Client(timeout=15.0) as client:
                r = client.get(url, headers=self._sb_headers())
            if r.status_code == 200 and isinstance(r.json(), list):
                return r.json()
            print(f"[Brain-Cloud WARN] Supabase pull {table} HTTP {r.status_code}: {r.text[:120]}")
        except Exception as exc:
            print(f"[Brain-Cloud WARN] Supabase pull {table} skipped: {exc}")
        return []

    def sync_from_cloud(self) -> Dict[str, int]:
        """Hydrate local SQLite from Supabase (essential for fresh GitHub Actions runners)."""
        counts = {"watchlist": 0, "playbooks": 0, "produced": 0}
        if not self.cloud_enabled:
            return counts
        with self._conn() as con:
            for r in self._sb_select("watchlist_channels", limit=300):
                if r.get("handle") and r.get("niche"):
                    con.execute(
                        """
                        INSERT INTO watchlist_channels (handle, channel_id, niche, display_name, median_views, last_scanned_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(handle) DO UPDATE SET
                            channel_id=CASE WHEN excluded.channel_id != '' THEN excluded.channel_id ELSE watchlist_channels.channel_id END,
                            median_views=MAX(watchlist_channels.median_views, excluded.median_views),
                            last_scanned_at=CASE WHEN excluded.last_scanned_at > watchlist_channels.last_scanned_at THEN excluded.last_scanned_at ELSE watchlist_channels.last_scanned_at END
                        """,
                        (
                            str(r["handle"]),
                            str(r.get("channel_id") or ""),
                            str(r["niche"]),
                            str(r.get("display_name") or r["handle"]),
                            int(r.get("median_views") or 0),
                            str(r.get("last_scanned_at") or ""),
                        ),
                    )
                    counts["watchlist"] += 1

            for r in self._sb_select("niche_playbooks", limit=50):
                if r.get("niche"):
                    con.execute(
                        """
                        INSERT INTO niche_playbooks (niche, winning_hooks_json, viral_angles_json, recommended_style, avoid_patterns_json, top_ideas_json, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(niche) DO UPDATE SET
                            winning_hooks_json=excluded.winning_hooks_json,
                            viral_angles_json=excluded.viral_angles_json,
                            recommended_style=excluded.recommended_style,
                            avoid_patterns_json=excluded.avoid_patterns_json,
                            top_ideas_json=excluded.top_ideas_json,
                            updated_at=excluded.updated_at
                        WHERE excluded.updated_at >= COALESCE(niche_playbooks.updated_at, '')
                        """,
                        (
                            str(r["niche"]),
                            str(r.get("winning_hooks_json") or "[]"),
                            str(r.get("viral_angles_json") or "[]"),
                            str(r.get("recommended_style") or "aevy_doc"),
                            str(r.get("avoid_patterns_json") or "[]"),
                            str(r.get("top_ideas_json") or "[]"),
                            str(r.get("updated_at") or ""),
                        ),
                    )
                    counts["playbooks"] += 1

            existing_topics = {
                str(x["topic"]).strip().lower()
                for x in con.execute("SELECT topic FROM produced_videos").fetchall()
            }
            for r in self._sb_select("produced_videos", limit=200):
                t = str(r.get("topic") or "").strip()
                if t and t.lower() not in existing_topics:
                    con.execute(
                        "INSERT INTO produced_videos (niche, topic, style, video_path, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (
                            str(r.get("niche") or "breaking_news"),
                            t,
                            str(r.get("style") or "aevy_doc"),
                            str(r.get("video_path") or ""),
                            str(r.get("status") or "rendered"),
                            str(r.get("created_at") or utc_now()),
                        ),
                    )
                    existing_topics.add(t.lower())
                    counts["produced"] += 1
        return counts

    def sync_local_to_cloud(self) -> Dict[str, int]:
        """Push existing local SQLite brain state up to Supabase."""
        pushed = {"watchlist": 0, "playbooks": 0, "outliers": 0, "produced": 0}
        if not self.cloud_enabled:
            return pushed
        with self._conn() as con:
            wl = [dict(r) for r in con.execute("SELECT * FROM watchlist_channels").fetchall()]
            if wl and self._sb_upsert("watchlist_channels", wl, "handle"):
                pushed["watchlist"] = len(wl)
            pbs = [dict(r) for r in con.execute("SELECT * FROM niche_playbooks").fetchall()]
            if pbs and self._sb_upsert("niche_playbooks", pbs, "niche"):
                pushed["playbooks"] = len(pbs)
            outs = [dict(r) for r in con.execute("SELECT * FROM viral_outliers ORDER BY created_at DESC LIMIT 150").fetchall()]
            if outs and self._sb_upsert("viral_outliers", outs, "video_id"):
                pushed["outliers"] = len(outs)
            prods_raw = [dict(r) for r in con.execute("SELECT niche, topic, style, video_path, status, created_at FROM produced_videos").fetchall()]
            prods = []
            seen_k = set()
            for pr in prods_raw:
                tk = re.sub(r"[^a-z0-9]+", "-", str(pr.get("topic") or "").lower()).strip("-")[:90]
                if tk and tk not in seen_k:
                    seen_k.add(tk)
                    pr["topic_key"] = tk
                    prods.append(pr)
            if prods and self._sb_upsert("produced_videos", prods, "topic_key"):
                pushed["produced"] = len(prods)
        return pushed


    # --- Watchlist Operations ---
    def seed_watchlist(self, default_map: Dict[str, List[Dict[str, str]]]) -> None:
        with self._conn() as con:
            for niche, chans in default_map.items():
                for c in chans:
                    handle = c["handle"].strip()
                    if not handle.startswith("@"):
                        handle = "@" + handle
                    con.execute(
                        """
                        INSERT OR IGNORE INTO watchlist_channels (handle, channel_id, niche, display_name, median_views, last_scanned_at)
                        VALUES (?, '', ?, ?, 0, '')
                        """,
                        (handle, niche, c.get("name") or handle),
                    )

    def add_channel(self, handle: str, niche: str, display_name: str = "") -> None:
        h = handle.strip()
        if not h.startswith("@"):
            h = "@" + h
        with self._conn() as con:
            con.execute(
                """
                INSERT INTO watchlist_channels (handle, channel_id, niche, display_name, median_views, last_scanned_at)
                VALUES (?, '', ?, ?, 0, '')
                ON CONFLICT(handle) DO UPDATE SET niche=excluded.niche
                """,
                (h, niche.strip().lower(), display_name or h),
            )

    def get_watchlist(self, niche: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._conn() as con:
            if niche:
                rows = con.execute("SELECT * FROM watchlist_channels WHERE niche=? ORDER BY handle", (niche,)).fetchall()
            else:
                rows = con.execute("SELECT * FROM watchlist_channels ORDER BY niche, handle").fetchall()
        return [dict(r) for r in rows]

    def update_channel_meta(self, handle: str, channel_id: str, median_views: int) -> None:
        now = utc_now()
        with self._conn() as con:
            con.execute(
                "UPDATE watchlist_channels SET channel_id=?, median_views=?, last_scanned_at=? WHERE handle=?",
                (channel_id, int(median_views), now, handle),
            )
            row = con.execute("SELECT * FROM watchlist_channels WHERE handle=?", (handle,)).fetchone()
        if row:
            self._sb_upsert("watchlist_channels", [dict(row)], "handle")

    # --- Viral Outliers Operations ---
    def save_outliers(self, items: List[Dict[str, Any]]) -> int:
        if not items:
            return 0
        now = utc_now()
        sb_rows = []
        with self._conn() as con:
            for it in items:
                row = {
                    "video_id": str(it["video_id"]),
                    "channel_handle": str(it["channel_handle"]),
                    "niche": str(it["niche"]),
                    "title": str(it["title"]),
                    "url": str(it["url"]),
                    "published_at": str(it.get("published_at") or ""),
                    "views": int(it.get("views") or 0),
                    "median_views": int(it.get("median_views") or 0),
                    "outlier_score": float(it.get("outlier_score") or 1.0),
                    "views_per_hour": float(it.get("views_per_hour") or 0.0),
                    "created_at": now,
                }
                con.execute(
                    """
                    INSERT INTO viral_outliers
                      (video_id, channel_handle, niche, title, url, published_at, views, median_views, outlier_score, views_per_hour, created_at)
                    VALUES
                      (:video_id, :channel_handle, :niche, :title, :url, :published_at, :views, :median_views, :outlier_score, :views_per_hour, :created_at)
                    ON CONFLICT(video_id) DO UPDATE SET
                      views=excluded.views,
                      median_views=excluded.median_views,
                      outlier_score=excluded.outlier_score,
                      views_per_hour=excluded.views_per_hour,
                      created_at=excluded.created_at
                    """,
                    row,
                )
                sb_rows.append(row)
        self._sb_upsert("viral_outliers", sb_rows, "video_id")
        return len(sb_rows)

    def get_top_outliers(self, niche: Optional[str] = None, limit: int = 15) -> List[Dict[str, Any]]:
        with self._conn() as con:
            if niche:
                rows = con.execute(
                    """
                    SELECT * FROM viral_outliers
                    WHERE niche=?
                    ORDER BY (outlier_score * 0.65 + (CASE WHEN views_per_hour > 500 THEN 1.5 ELSE 0 END)) DESC, views DESC
                    LIMIT ?
                    """,
                    (niche, limit),
                ).fetchall()
            else:
                rows = con.execute(
                    "SELECT * FROM viral_outliers ORDER BY outlier_score DESC, views DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    # --- Playbook Operations ---
    def save_playbook(self, niche: str, playbook: Dict[str, Any]) -> None:
        now = utc_now()
        row = {
            "niche": niche,
            "winning_hooks_json": json.dumps(playbook.get("winning_hooks") or [], ensure_ascii=False),
            "viral_angles_json": json.dumps(playbook.get("viral_angles") or [], ensure_ascii=False),
            "recommended_style": str(playbook.get("recommended_style") or "aevy_doc"),
            "avoid_patterns_json": json.dumps(playbook.get("avoid_patterns") or [], ensure_ascii=False),
            "top_ideas_json": json.dumps(playbook.get("top_ideas") or [], ensure_ascii=False),
            "updated_at": now,
        }
        with self._conn() as con:
            con.execute(
                """
                INSERT INTO niche_playbooks
                    (niche, winning_hooks_json, viral_angles_json, recommended_style, avoid_patterns_json, top_ideas_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(niche) DO UPDATE SET
                    winning_hooks_json=excluded.winning_hooks_json,
                    viral_angles_json=excluded.viral_angles_json,
                    recommended_style=excluded.recommended_style,
                    avoid_patterns_json=excluded.avoid_patterns_json,
                    top_ideas_json=excluded.top_ideas_json,
                    updated_at=excluded.updated_at
                """,
                (
                    row["niche"],
                    row["winning_hooks_json"],
                    row["viral_angles_json"],
                    row["recommended_style"],
                    row["avoid_patterns_json"],
                    row["top_ideas_json"],
                    row["updated_at"],
                ),
            )
        self._sb_upsert("niche_playbooks", [row], "niche")


    def get_playbook(self, niche: str) -> Optional[Dict[str, Any]]:
        with self._conn() as con:
            row = con.execute("SELECT * FROM niche_playbooks WHERE niche=?", (niche,)).fetchone()
        if not row:
            return None
        return {
            "niche": row["niche"],
            "winning_hooks": json.loads(row["winning_hooks_json"] or "[]"),
            "viral_angles": json.loads(row["viral_angles_json"] or "[]"),
            "recommended_style": row["recommended_style"] or "aevy_doc",
            "avoid_patterns": json.loads(row["avoid_patterns_json"] or "[]"),
            "top_ideas": json.loads(row["top_ideas_json"] or "[]"),
            "updated_at": row["updated_at"],
        }

    def get_all_playbooks(self) -> List[Dict[str, Any]]:
        with self._conn() as con:
            rows = con.execute("SELECT niche FROM niche_playbooks ORDER BY niche").fetchall()
        return [pb for r in rows if (pb := self.get_playbook(r["niche"]))]

    # --- Scheduled Posts & Approval Queue Operations ---
    def _hydrate_post(self, row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
        if not row:
            return None
        d = dict(row)
        d["script_plan"] = json.loads(d.pop("script_json", "{}") or "{}")
        d["feedback_log"] = json.loads(d.pop("feedback_log_json", "[]") or "[]")
        d["reminder_sent"] = bool(d.get("reminder_sent", 0))
        return d

    def create_scheduled_post(
        self,
        niche: str,
        topic: str,
        style: str,
        scheduled_for_ist: str,
        video_path: str,
        script_plan: Optional[Dict[str, Any]] = None,
        mode: str = "scheduled",
    ) -> int:
        now = utc_now()
        with self._conn() as con:
            cur = con.execute(
                """
                INSERT INTO scheduled_posts
                  (niche, topic, style, mode, scheduled_for_ist, video_path, script_json, feedback_log_json, version, status, tg_message_id, reminder_sent, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, '[]', 1, 'pending_approval', 0, 0, ?, ?)
                """,
                (niche, topic, style, mode, scheduled_for_ist, video_path, json.dumps(script_plan or {}, ensure_ascii=False), now, now),
            )
            return int(cur.lastrowid)

    def get_scheduled_post(self, draft_id: int) -> Optional[Dict[str, Any]]:
        with self._conn() as con:
            row = con.execute("SELECT * FROM scheduled_posts WHERE id=?", (int(draft_id),)).fetchone()
        return self._hydrate_post(row)

    def get_post_by_tg_message(self, tg_message_id: int) -> Optional[Dict[str, Any]]:
        with self._conn() as con:
            row = con.execute(
                "SELECT * FROM scheduled_posts WHERE tg_message_id=? ORDER BY id DESC LIMIT 1",
                (int(tg_message_id),),
            ).fetchone()
        return self._hydrate_post(row)

    def get_latest_active_draft(self) -> Optional[Dict[str, Any]]:
        with self._conn() as con:
            row = con.execute(
                "SELECT * FROM scheduled_posts WHERE status IN ('pending_approval', 'revising') ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return self._hydrate_post(row)

    def list_scheduled_posts(self, statuses: Optional[List[str]] = None, limit: int = 15) -> List[Dict[str, Any]]:
        with self._conn() as con:
            if statuses:
                qs = ",".join("?" for _ in statuses)
                rows = con.execute(
                    f"SELECT * FROM scheduled_posts WHERE status IN ({qs}) ORDER BY scheduled_for_ist ASC LIMIT ?",
                    (*statuses, limit),
                ).fetchall()
            else:
                rows = con.execute(
                    "SELECT * FROM scheduled_posts ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [self._hydrate_post(r) for r in rows if r]

    def update_scheduled_post(self, draft_id: int, **fields: Any) -> None:
        if not fields:
            return
        now = utc_now()
        cols = []
        vals = []
        for k, v in fields.items():
            if k == "script_plan":
                cols.append("script_json=?")
                vals.append(json.dumps(v or {}, ensure_ascii=False))
            elif k == "feedback_log":
                cols.append("feedback_log_json=?")
                vals.append(json.dumps(v or [], ensure_ascii=False))
            elif k == "reminder_sent":
                cols.append("reminder_sent=?")
                vals.append(1 if v else 0)
            else:
                cols.append(f"{k}=?")
                vals.append(v)
        cols.append("updated_at=?")
        vals.append(now)
        vals.append(int(draft_id))
        with self._conn() as con:
            con.execute(f"UPDATE scheduled_posts SET {', '.join(cols)} WHERE id=?", vals)

    # --- Produced Videos Log ---
    def log_produced_video(self, niche: str, topic: str, style: str, video_path: str, status: str = "rendered") -> None:
        now = utc_now()
        with self._conn() as con:
            con.execute(
                "INSERT INTO produced_videos (niche, topic, style, video_path, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (niche, topic, style, video_path, status, now),
            )
        tkey = re.sub(r"[^a-z0-9]+", "-", str(topic or "").lower()).strip("-")[:90] or f"vid-{int(datetime.now().timestamp())}"
        self._sb_upsert(
            "produced_videos",
            [{"topic_key": tkey, "niche": niche, "topic": topic, "style": style, "video_path": video_path, "status": status, "created_at": now}],
            "topic_key",
        )


    def get_recent_produced_topics(self, limit: int = 35) -> List[str]:
        with self._conn() as con:
            r1 = con.execute("SELECT topic FROM produced_videos ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            r2 = con.execute("SELECT topic FROM scheduled_posts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        seen = []
        for r in list(r1) + list(r2):
            t = str(r["topic"])
            if t not in seen:
                seen.append(t)
        return seen[:limit]

    def stats_summary(self) -> Dict[str, Any]:
        with self._conn() as con:
            ch_n = con.execute("SELECT COUNT(*) FROM watchlist_channels").fetchone()[0]
            out_n = con.execute("SELECT COUNT(*) FROM viral_outliers").fetchone()[0]
            pb_n = con.execute("SELECT COUNT(*) FROM niche_playbooks").fetchone()[0]
            pend_n = con.execute("SELECT COUNT(*) FROM scheduled_posts WHERE status='pending_approval'").fetchone()[0]
            appr_n = con.execute("SELECT COUNT(*) FROM scheduled_posts WHERE status='approved'").fetchone()[0]
            vid_n = con.execute("SELECT COUNT(*) FROM produced_videos").fetchone()[0]
        return {
            "channels": ch_n,
            "tracked_videos": out_n,
            "playbooks": pb_n,
            "pending_approval": pend_n,
            "approved_scheduled": appr_n,
            "produced_videos": vid_n,
            "cloud_supabase": self.cloud_enabled,
        }
