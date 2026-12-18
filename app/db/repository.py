"""Repository pattern over SQLite tables."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .database import get_conn


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _row_to_repo(row: Any) -> Dict[str, Any]:
    d = dict(row)
    raw_analysis = d.pop("analysis_json", "") or ""
    if raw_analysis:
        try:
            d["analysis"] = json.loads(raw_analysis)
        except ValueError:
            d["analysis"] = None
    else:
        d["analysis"] = None
    return d


def _row_to_job(row: Any) -> Dict[str, Any]:
    d = dict(row)
    raw_res = d.pop("result_json", "") or ""
    if raw_res:
        try:
            d["result"] = json.loads(raw_res)
        except ValueError:
            d["result"] = None
    else:
        d["result"] = None
    return d


class Repository:
    """Data-access layer with explicit ownership checks for user resources."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    # ------------------------------------------------------------------ users

    def create_user(self, username: str, email: str, password_hash: str) -> Dict[str, Any]:
        now = utc_now_iso()
        with get_conn(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (username, email, password_hash, now),
            )
            uid = cur.lastrowid
            row = conn.execute(
                "SELECT id, username, email, created_at FROM users WHERE id = ?", (uid,)
            ).fetchone()
            return dict(row)

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        with get_conn(self.db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        with get_conn(self.db_path) as conn:
            row = conn.execute(
                "SELECT id, username, email, created_at FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            return dict(row) if row else None

    # ------------------------------------------------------------------ repos

    def upsert_repos(self, items: List[Dict[str, Any]]) -> int:
        now = utc_now_iso()
        count = 0
        with get_conn(self.db_path) as conn:
            for item in items:
                full_name = item["full_name"]
                owner = item.get("owner") or full_name.split("/", 1)[0]
                name = item.get("name") or full_name.split("/", 1)[-1]
                conn.execute(
                    """
                    INSERT INTO repos (
                        full_name, owner, name, description, language, stars, forks,
                        today_stars, category, url, readme_excerpt, source_mode, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(full_name) DO UPDATE SET
                        description = CASE WHEN excluded.description != '' THEN excluded.description ELSE repos.description END,
                        language = CASE WHEN excluded.language != '' THEN excluded.language ELSE repos.language END,
                        stars = MAX(repos.stars, excluded.stars),
                        forks = MAX(repos.forks, excluded.forks),
                        today_stars = excluded.today_stars,
                        category = excluded.category,
                        url = excluded.url,
                        readme_excerpt = CASE WHEN excluded.readme_excerpt != '' THEN excluded.readme_excerpt ELSE repos.readme_excerpt END,
                        source_mode = excluded.source_mode,
                        updated_at = excluded.updated_at
                    """,
                    (
                        full_name,
                        owner,
                        name,
                        item.get("description", ""),
                        item.get("language", ""),
                        int(item.get("stars", 0)),
                        int(item.get("forks", 0)),
                        int(item.get("today_stars", 0)),
                        item.get("category", "AI / Tooling"),
                        item.get("url") or f"https://github.com/{full_name}",
                        item.get("readme_excerpt", ""),
                        item.get("source_mode", "live"),
                        now,
                    ),
                )
                count += 1
        return count

    def count_repos(self) -> int:
        with get_conn(self.db_path) as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM repos").fetchone()
            return int(row["cnt"]) if row else 0

    def list_repos(
        self,
        category: str = "",
        language: str = "",
        q: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        where: List[str] = []
        params: List[Any] = []
        if category and category.lower() != "all":
            where.append("category = ?")
            params.append(category)
        if language and language.lower() != "all":
            where.append("LOWER(language) = LOWER(?)")
            params.append(language)
        if q:
            where.append("(LOWER(full_name) LIKE ? OR LOWER(description) LIKE ?)")
            like = f"%{q.strip().lower()}%"
            params.extend([like, like])

        clause = ("WHERE " + " AND ".join(where)) if where else ""
        with get_conn(self.db_path) as conn:
            total_row = conn.execute(f"SELECT COUNT(*) AS cnt FROM repos {clause}", params).fetchone()
            total = int(total_row["cnt"]) if total_row else 0
            rows = conn.execute(
                f"""
                SELECT * FROM repos {clause}
                ORDER BY today_stars DESC, stars DESC, full_name ASC
                LIMIT ? OFFSET ?
                """,
                [*params, max(1, min(limit, 200)), max(0, offset)],
            ).fetchall()
            cats = conn.execute(
                "SELECT category, COUNT(*) AS cnt FROM repos GROUP BY category ORDER BY cnt DESC"
            ).fetchall()
        return {
            "total": total,
            "items": [_row_to_repo(r) for r in rows],
            "categories": {r["category"]: r["cnt"] for r in cats},
        }

    def get_repo(self, full_name: str) -> Optional[Dict[str, Any]]:
        with get_conn(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM repos WHERE LOWER(full_name) = LOWER(?)", (full_name,)
            ).fetchone()
            return _row_to_repo(row) if row else None

    def save_repo_analysis(
        self,
        full_name: str,
        readme_excerpt: str,
        analysis: Dict[str, Any],
        category: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        serialized = json.dumps(analysis, ensure_ascii=False)
        with get_conn(self.db_path) as conn:
            if category:
                conn.execute(
                    """
                    UPDATE repos
                    SET readme_excerpt = CASE WHEN ? != '' THEN ? ELSE readme_excerpt END,
                        analysis_json = ?,
                        category = ?,
                        updated_at = ?
                    WHERE LOWER(full_name) = LOWER(?)
                    """,
                    (readme_excerpt, readme_excerpt, serialized, category, now, full_name),
                )
            else:
                conn.execute(
                    """
                    UPDATE repos
                    SET readme_excerpt = CASE WHEN ? != '' THEN ? ELSE readme_excerpt END,
                        analysis_json = ?,
                        updated_at = ?
                    WHERE LOWER(full_name) = LOWER(?)
                    """,
                    (readme_excerpt, readme_excerpt, serialized, now, full_name),
                )
            row = conn.execute(
                "SELECT * FROM repos WHERE LOWER(full_name) = LOWER(?)", (full_name,)
            ).fetchone()
            return _row_to_repo(row) if row else None

    # ------------------------------------------------------------------ jobs

    def create_job(
        self,
        job_id: str,
        repo_full_name: str,
        requested_by: Optional[int],
        status: str = "queued",
        progress: int = 0,
        step_message: str = "已加入异步分析队列",
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        with get_conn(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO analysis_jobs (
                    id, repo_full_name, requested_by, status, progress,
                    step_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (job_id, repo_full_name, requested_by, status, progress, step_message, now, now),
            )
            row = conn.execute("SELECT * FROM analysis_jobs WHERE id = ?", (job_id,)).fetchone()
            return _row_to_job(row)

    def update_job(
        self,
        job_id: str,
        status: str,
        progress: int,
        step_message: str,
        result: Optional[Dict[str, Any]] = None,
        error_message: str = "",
    ) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        res_json = json.dumps(result, ensure_ascii=False) if result is not None else ""
        with get_conn(self.db_path) as conn:
            conn.execute(
                """
                UPDATE analysis_jobs
                SET status = ?, progress = ?, step_message = ?,
                    result_json = CASE WHEN ? != '' THEN ? ELSE result_json END,
                    error_message = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, progress, step_message, res_json, res_json, error_message, now, job_id),
            )
            row = conn.execute("SELECT * FROM analysis_jobs WHERE id = ?", (job_id,)).fetchone()
            return _row_to_job(row) if row else None

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with get_conn(self.db_path) as conn:
            row = conn.execute("SELECT * FROM analysis_jobs WHERE id = ?", (job_id,)).fetchone()
            return _row_to_job(row) if row else None

    def list_jobs(self, limit: int = 20) -> List[Dict[str, Any]]:
        with get_conn(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM analysis_jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [_row_to_job(r) for r in rows]

    # ------------------------------------------------------------------ watchlist & notes

    def add_watchlist(self, user_id: int, repo_full_name: str, study_status: str = "todo") -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        with get_conn(self.db_path) as conn:
            repo = conn.execute(
                "SELECT id FROM repos WHERE LOWER(full_name) = LOWER(?)", (repo_full_name,)
            ).fetchone()
            if not repo:
                return None
            conn.execute(
                """
                INSERT INTO watchlist_items (user_id, repo_id, study_status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, repo_id) DO UPDATE SET
                    study_status = excluded.study_status,
                    updated_at = excluded.updated_at
                """,
                (user_id, repo["id"], study_status, now, now),
            )
            row = conn.execute(
                """
                SELECT w.id, w.user_id, w.study_status, w.created_at, w.updated_at,
                       r.full_name, r.description, r.language, r.stars, r.category, r.url
                FROM watchlist_items w
                JOIN repos r ON r.id = w.repo_id
                WHERE w.user_id = ? AND w.repo_id = ?
                """,
                (user_id, repo["id"]),
            ).fetchone()
            return dict(row) if row else None

    def list_watchlist(self, user_id: int) -> List[Dict[str, Any]]:
        with get_conn(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT w.id, w.user_id, w.study_status, w.created_at, w.updated_at,
                       r.full_name, r.description, r.language, r.stars, r.category, r.url,
                       (SELECT COUNT(*) FROM study_notes n WHERE n.watchlist_id = w.id) AS notes_count
                FROM watchlist_items w
                JOIN repos r ON r.id = w.repo_id
                WHERE w.user_id = ?
                ORDER BY w.updated_at DESC
                """,
                (user_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def update_watchlist_status(self, user_id: int, item_id: int, study_status: str) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        with get_conn(self.db_path) as conn:
            cur = conn.execute(
                "UPDATE watchlist_items SET study_status = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (study_status, now, item_id, user_id),
            )
            if cur.rowcount == 0:
                return None
            row = conn.execute(
                """
                SELECT w.id, w.user_id, w.study_status, w.created_at, w.updated_at,
                       r.full_name, r.description, r.language, r.stars, r.category, r.url
                FROM watchlist_items w
                JOIN repos r ON r.id = w.repo_id
                WHERE w.id = ? AND w.user_id = ?
                """,
                (item_id, user_id),
            ).fetchone()
            return dict(row) if row else None

    def delete_watchlist(self, user_id: int, item_id: int) -> bool:
        with get_conn(self.db_path) as conn:
            cur = conn.execute(
                "DELETE FROM watchlist_items WHERE id = ? AND user_id = ?", (item_id, user_id)
            )
            return cur.rowcount > 0

    def list_notes(self, user_id: int, item_id: int) -> Optional[List[Dict[str, Any]]]:
        with get_conn(self.db_path) as conn:
            owner_row = conn.execute(
                "SELECT id FROM watchlist_items WHERE id = ? AND user_id = ?", (item_id, user_id)
            ).fetchone()
            if not owner_row:
                return None
            rows = conn.execute(
                "SELECT * FROM study_notes WHERE watchlist_id = ? ORDER BY updated_at DESC",
                (item_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def create_note(self, user_id: int, item_id: int, title: str, content_md: str) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        with get_conn(self.db_path) as conn:
            owner_row = conn.execute(
                "SELECT id FROM watchlist_items WHERE id = ? AND user_id = ?", (item_id, user_id)
            ).fetchone()
            if not owner_row:
                return None
            cur = conn.execute(
                "INSERT INTO study_notes (watchlist_id, title, content_md, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (item_id, title, content_md, now, now),
            )
            row = conn.execute("SELECT * FROM study_notes WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row) if row else None

    def update_note(self, user_id: int, note_id: int, title: str, content_md: str) -> Optional[Dict[str, Any]]:
        now = utc_now_iso()
        with get_conn(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT n.id FROM study_notes n
                JOIN watchlist_items w ON w.id = n.watchlist_id
                WHERE n.id = ? AND w.user_id = ?
                """,
                (note_id, user_id),
            ).fetchone()
            if not row:
                return None
            conn.execute(
                "UPDATE study_notes SET title = ?, content_md = ?, updated_at = ? WHERE id = ?",
                (title, content_md, now, note_id),
            )
            updated = conn.execute("SELECT * FROM study_notes WHERE id = ?", (note_id,)).fetchone()
            return dict(updated) if updated else None

    def delete_note(self, user_id: int, note_id: int) -> bool:
        with get_conn(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT n.id FROM study_notes n
                JOIN watchlist_items w ON w.id = n.watchlist_id
                WHERE n.id = ? AND w.user_id = ?
                """,
                (note_id, user_id),
            ).fetchone()
            if not row:
                return False
            cur = conn.execute("DELETE FROM study_notes WHERE id = ?", (note_id,))
            return cur.rowcount > 0
