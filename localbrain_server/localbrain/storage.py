import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List


class RunStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = Path(db_path)
        self._init_db()

    def add_run(self, kind: str, input_text: str, route: str, model: str, response: str, meta: Dict[str, Any]) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                insert into runs(created_at, kind, input_text, route, model, response, meta_json)
                values(?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(time.time()),
                    kind,
                    input_text,
                    route,
                    model,
                    response,
                    json.dumps(meta, ensure_ascii=False),
                ),
            )
            return int(cursor.lastrowid)

    def list_runs(self, limit: int = 20) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                select id, created_at, kind, route, model, input_text, response, meta_json
                from runs
                order by id desc
                limit ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                **dict(row),
                "meta": json.loads(row["meta_json"]),
            }
            for row in rows
        ]

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                create table if not exists runs(
                    id integer primary key autoincrement,
                    created_at integer not null,
                    kind text not null,
                    input_text text not null,
                    route text not null,
                    model text not null,
                    response text not null,
                    meta_json text not null
                )
                """
            )

