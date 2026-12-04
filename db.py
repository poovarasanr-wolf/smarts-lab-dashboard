"""SQLite access layer. All writes are atomic and invalidate cached reads."""

import datetime
import json
import sqlite3

import pandas as pd
import streamlit as st

from config import DB_PATH


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=60.0, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=60000;")
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS stock (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_code TEXT UNIQUE,
                description TEXT UNIQUE,
                category TEXT DEFAULT 'Hardware Kit',
                shelf TEXT DEFAULT 'Rack A',
                total_count INTEGER,
                issued INTEGER DEFAULT 0,
                damage INTEGER DEFAULT 0,
                balance INTEGER,
                min_threshold INTEGER DEFAULT 2
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS requests (
                request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_name TEXT,
                roll_number TEXT,
                phone TEXT,
                faculty_name TEXT,
                faculty_empid TEXT,
                faculty_phone TEXT,
                usage_type TEXT DEFAULT 'INSIDE_LAB',
                items_json TEXT,
                items_summary TEXT,
                purpose TEXT,
                status TEXT DEFAULT 'PENDING_INCHARGE',
                request_date TEXT,
                return_due_date TEXT,
                incharge_action_by TEXT,
                incharge_action_date TEXT,
                action_by TEXT,
                issued_date TEXT,
                return_date TEXT,
                damage_on_return INTEGER DEFAULT 0
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS transfers (
                transfer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_lab TEXT,
                description TEXT,
                quantity INTEGER,
                contact_person TEXT,
                contact_phone TEXT,
                status TEXT DEFAULT 'DISPATCHED',
                dispatch_date TEXT,
                return_due_date TEXT,
                return_date TEXT,
                action_by TEXT
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS student_letter_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid TEXT UNIQUE,
                student_name TEXT,
                roll_number TEXT,
                student_school TEXT,
                year_of_study TEXT,
                email TEXT,
                phone TEXT,
                from_date TEXT,
                to_date TEXT,
                purpose_regarding TEXT,
                usage_type TEXT DEFAULT 'INSIDE_LAB',
                incharge_usage_type TEXT DEFAULT '',
                request_category TEXT DEFAULT 'COMPONENTS',
                comments TEXT DEFAULT '',
                faculty_name TEXT,
                faculty_emp_id TEXT,
                faculty_mobile TEXT,
                faculty_school TEXT,
                items_json TEXT,
                items_summary TEXT,
                status TEXT DEFAULT 'PENDING_SIGNATURE',
                created_at TEXT,
                incharge_approval_date TEXT,
                incharge_action_by TEXT,
                incharge_rejection_date TEXT,
                incharge_rejection_by TEXT,
                assistant_approval_date TEXT,
                assistant_action_by TEXT,
                assistant_rejection_date TEXT,
                assistant_rejection_by TEXT,
                linked_request_id INTEGER
            )
            """
        )
        for ddl in (
            "ALTER TABLE requests ADD COLUMN incharge_action_by TEXT",
            "ALTER TABLE requests ADD COLUMN incharge_action_date TEXT",
            "ALTER TABLE student_letter_requests ADD COLUMN usage_type TEXT DEFAULT 'INSIDE_LAB'",
            "ALTER TABLE student_letter_requests ADD COLUMN incharge_usage_type TEXT DEFAULT ''",
            "ALTER TABLE student_letter_requests ADD COLUMN request_category TEXT DEFAULT 'COMPONENTS'",
            "ALTER TABLE student_letter_requests ADD COLUMN comments TEXT DEFAULT ''",
            "ALTER TABLE student_letter_requests ADD COLUMN incharge_rejection_date TEXT",
            "ALTER TABLE student_letter_requests ADD COLUMN incharge_rejection_by TEXT",
            "ALTER TABLE student_letter_requests ADD COLUMN assistant_rejection_date TEXT",
            "ALTER TABLE student_letter_requests ADD COLUMN assistant_rejection_by TEXT",
        ):
            try:
                c.execute(ddl)
            except sqlite3.OperationalError:
                pass
        # Approved letters created before incharge_usage_type existed stored the
        # in-charge's choice in usage_type; copy it into the new column.
        c.execute(
            """
            UPDATE student_letter_requests
            SET incharge_usage_type = usage_type
            WHERE status IN ('APPROVED_BY_INCHARGE', 'APPROVED_BY_ASSISTANT')
              AND (incharge_usage_type IS NULL OR incharge_usage_type = '')
            """
        )
        # Repair records rejected by the old logic, which stored the rejection
        # date in the approval column.
        c.execute(
            """
            UPDATE student_letter_requests
            SET incharge_rejection_date = COALESCE(incharge_rejection_date, incharge_approval_date),
                incharge_rejection_by = COALESCE(incharge_rejection_by, incharge_action_by),
                incharge_approval_date = NULL,
                incharge_action_by = NULL
            WHERE status = 'REJECTED_BY_INCHARGE'
              AND incharge_approval_date IS NOT NULL
            """
        )
        c.execute(
            """
            UPDATE student_letter_requests
            SET assistant_rejection_date = COALESCE(assistant_rejection_date, assistant_approval_date),
                assistant_rejection_by = COALESCE(assistant_rejection_by, assistant_action_by),
                assistant_approval_date = NULL,
                assistant_action_by = NULL
            WHERE status = 'REJECTED_BY_ASSISTANT'
              AND assistant_approval_date IS NOT NULL
            """
        )
        conn.commit()


def clear_cache() -> None:
    """Call after every write so cached tables never go stale."""
    st.cache_data.clear()


@st.cache_data(ttl="30s", max_entries=20)
def load_stock() -> pd.DataFrame:
    with get_db() as conn:
        return pd.read_sql("SELECT * FROM stock ORDER BY id", conn)


@st.cache_data(ttl="15s", max_entries=20)
def load_all_requests() -> pd.DataFrame:
    with get_db() as conn:
        return pd.read_sql("SELECT * FROM requests ORDER BY request_id DESC", conn)


@st.cache_data(ttl="15s", max_entries=20)
def load_requests_by_status(status: str) -> pd.DataFrame:
    with get_db() as conn:
        return pd.read_sql(
            "SELECT * FROM requests WHERE status = ? ORDER BY request_id DESC",
            conn,
            params=(status,),
        )


@st.cache_data(ttl="15s", max_entries=20)
def load_transfers(status: str | None = None) -> pd.DataFrame:
    with get_db() as conn:
        if status:
            return pd.read_sql(
                "SELECT * FROM transfers WHERE status = ? ORDER BY transfer_id DESC",
                conn,
                params=(status,),
            )
        return pd.read_sql("SELECT * FROM transfers ORDER BY transfer_id DESC", conn)


def integrity_issues() -> pd.DataFrame:
    """Rows where balance does not equal total - issued - damage, or is negative."""
    with get_db() as conn:
        return pd.read_sql(
            """
            SELECT id, item_code, description, total_count, issued, damage, balance
            FROM stock
            WHERE balance < 0 OR balance != (total_count - issued - damage)
            """,
            conn,
        )


def update_request_status(
    request_id: int,
    status: str,
    actor: str,
    *,
    incharge: bool = False,
) -> None:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_db() as conn:
        if incharge:
            conn.execute(
                "UPDATE requests SET status = ?, incharge_action_by = ?, "
                "incharge_action_date = ? WHERE request_id = ?",
                (status, actor, now, request_id),
            )
        else:
            conn.execute(
                "UPDATE requests SET status = ?, action_by = ? WHERE request_id = ?",
                (status, actor, request_id),
            )
        conn.commit()
    clear_cache()


def issue_request(request_id: int, items: list[dict], actor: str) -> tuple[bool, str]:
    """Issue all requested items in one transaction; never oversells stock."""
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        for item in items:
            desc = item["description"]
            qty = int(item["quantity"])
            cur = conn.execute(
                "UPDATE stock SET balance = balance - ?, issued = issued + ? "
                "WHERE description = ? AND balance >= ?",
                (qty, qty, desc, qty),
            )
            if cur.rowcount != 1:
                conn.rollback()
                return False, f"Insufficient stock or unknown item: {desc}"
        conn.execute(
            "UPDATE requests SET status = 'ISSUED', issued_date = ?, action_by = ? "
            "WHERE request_id = ?",
            (now, actor, request_id),
        )
        conn.commit()
    finally:
        conn.close()
    clear_cache()
    return True, "Request issued and stock updated."


def return_request(
    request_id: int,
    damage_map: dict[str, int],
    actor: str,
) -> tuple[bool, str]:
    """Return loaned items, crediting only undamaged units back to balance."""
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT items_json FROM requests WHERE request_id = ?",
            (request_id,),
        ).fetchone()
        if not row:
            return False, "Request not found."
        items = json.loads(row["items_json"] or "[]")
        conn.execute("BEGIN IMMEDIATE")
        total_damage = 0
        for item in items:
            desc = item["description"]
            issued_q = int(item["quantity"])
            dmg_q = max(0, min(int(damage_map.get(desc, 0)), issued_q))
            total_damage += dmg_q
            good_q = issued_q - dmg_q
            stock_row = conn.execute(
                "SELECT issued, damage, balance FROM stock WHERE description = ?",
                (desc,),
            ).fetchone()
            if not stock_row:
                continue
            conn.execute(
                "UPDATE stock SET issued = ?, damage = ?, balance = ? "
                "WHERE description = ?",
                (
                    max(0, stock_row["issued"] - issued_q),
                    stock_row["damage"] + dmg_q,
                    stock_row["balance"] + good_q,
                    desc,
                ),
            )
        conn.execute(
            "UPDATE requests SET status = 'RETURNED', return_date = ?, "
            "damage_on_return = ?, action_by = ? WHERE request_id = ?",
            (now, total_damage, actor, request_id),
        )
        conn.commit()
    finally:
        conn.close()
    clear_cache()
    return True, "Loan closed and stock replenished."


def dispatch_transfer(
    description: str,
    qty: int,
    target_lab: str,
    contact_person: str,
    contact_phone: str,
    due_date: str,
    actor: str,
) -> tuple[bool, str]:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            "UPDATE stock SET balance = balance - ?, issued = issued + ? "
            "WHERE description = ? AND balance >= ?",
            (qty, qty, description, qty),
        )
        if cur.rowcount != 1:
            conn.rollback()
            return False, "Insufficient stock or unknown item."
        conn.execute(
            """
            INSERT INTO transfers (
                target_lab, description, quantity, contact_person, contact_phone,
                status, dispatch_date, return_due_date, action_by
            ) VALUES (?, ?, ?, ?, ?, 'DISPATCHED', ?, ?, ?)
            """,
            (target_lab, description, qty, contact_person, contact_phone, now, due_date, actor),
        )
        conn.commit()
    finally:
        conn.close()
    clear_cache()
    return True, "Transfer dispatched and stock updated."


def receive_transfer(transfer_id: int, damage_qty: int = 0) -> tuple[bool, str]:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM transfers WHERE transfer_id = ? AND status = 'DISPATCHED'",
            (transfer_id,),
        ).fetchone()
        if not row:
            conn.rollback()
            return False, "Transfer not found or already returned."
        qty = int(row["quantity"])
        damage = max(0, min(int(damage_qty), qty))
        good = qty - damage
        conn.execute(
            "UPDATE stock SET issued = max(0, issued - ?), balance = balance + ?, "
            "damage = damage + ? WHERE description = ?",
            (qty, good, damage, row["description"]),
        )
        conn.execute(
            "UPDATE transfers SET status = 'RETURNED', return_date = ? WHERE transfer_id = ?",
            (now, transfer_id),
        )
        conn.commit()
    finally:
        conn.close()
    clear_cache()
    return True, "Transfer received back and stock updated."


def update_stock_item(
    item_id: int,
    item_code: str,
    description: str,
    category: str,
    shelf: str,
    total: int,
    damage: int,
    min_threshold: int,
) -> tuple[bool, str]:
    with get_db() as conn:
        row = conn.execute(
            "SELECT issued FROM stock WHERE id = ?", (item_id,)
        ).fetchone()
        if not row:
            return False, "Item not found."
        issued = int(row["issued"])
        balance = int(total) - issued - int(damage)
        if balance < 0:
            return False, "Total must be at least issued + damaged units."
        try:
            conn.execute(
                """
                UPDATE stock
                SET item_code = ?, description = ?, category = ?, shelf = ?,
                    total_count = ?, damage = ?, balance = ?, min_threshold = ?
                WHERE id = ?
                """,
                (
                    item_code,
                    description,
                    category,
                    shelf,
                    int(total),
                    int(damage),
                    balance,
                    int(min_threshold),
                    item_id,
                ),
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            return False, f"Duplicate code or description: {exc}"
    clear_cache()
    return True, "Component updated."


def add_stock_item(
    item_code: str,
    description: str,
    category: str,
    shelf: str,
    total: int,
    min_threshold: int,
) -> tuple[bool, str]:
    with get_db() as conn:
        exists = conn.execute(
            "SELECT COUNT(*) FROM stock WHERE UPPER(description) = UPPER(?) "
            "OR UPPER(item_code) = UPPER(?)",
            (description, item_code),
        ).fetchone()[0]
        if exists:
            return False, "A component with this name or code already exists."
        conn.execute(
            """
            INSERT INTO stock (
                item_code, description, category, shelf,
                total_count, issued, damage, balance, min_threshold
            ) VALUES (?, ?, ?, ?, ?, 0, 0, ?, ?)
            """,
            (
                item_code,
                description,
                category or "Hardware Kit",
                shelf or "Rack A",
                int(total),
                int(total),
                int(min_threshold),
            ),
        )
        conn.commit()
    clear_cache()
    return True, "Component added."


def save_student_request(data: dict) -> str:
    """Store a new student letter request and return its unique ID."""
    now = datetime.datetime.now()
    created = now.strftime("%Y-%m-%d %H:%M:%S")
    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO student_letter_requests (
                student_name, roll_number, student_school, year_of_study,
                email, phone, from_date, to_date, purpose_regarding, usage_type,
                request_category, comments, faculty_name, faculty_emp_id,
                faculty_mobile, faculty_school, items_json, items_summary,
                status, created_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'PENDING_SIGNATURE', ?)
            """,
            (
                data["student_name"],
                data["roll_number"],
                data["student_school"],
                data["year_of_study"],
                data["email"],
                data["phone"],
                data["from_date"],
                data["to_date"],
                data["purpose_regarding"],
                data.get("usage_type", "INSIDE_LAB"),
                data.get("request_category", "COMPONENTS"),
                data.get("comments", ""),
                data["faculty_name"],
                data["faculty_emp_id"],
                data["faculty_mobile"],
                data["faculty_school"],
                data["items_json"],
                data["items_summary"],
                created,
            ),
        )
        record_id = cur.lastrowid
        uid = f"SL-{now:%Y%m%d}-{record_id:04d}"
        conn.execute(
            "UPDATE student_letter_requests SET uid = ? WHERE id = ?", (uid, record_id)
        )
        conn.commit()
    clear_cache()
    return uid


@st.cache_data(ttl="10s", max_entries=20)
def load_student_letter_requests() -> pd.DataFrame:
    with get_db() as conn:
        return pd.read_sql(
            "SELECT * FROM student_letter_requests ORDER BY id DESC", conn
        )


def find_student_requests(query: str) -> pd.DataFrame:
    """Find requests by register number, Request ID, or mobile number."""
    needle = query.strip()
    if not needle:
        return pd.DataFrame()
    escaped = (
        needle.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )
    pattern = f"%{escaped}%"
    with get_db() as conn:
        return pd.read_sql(
            """
            SELECT * FROM student_letter_requests
            WHERE uid LIKE ? ESCAPE '\\'
               OR roll_number LIKE ? ESCAPE '\\'
               OR phone LIKE ? ESCAPE '\\'
            ORDER BY id DESC
            """,
            conn,
            params=(pattern, pattern, pattern),
        )


def get_student_request(uid: str) -> sqlite3.Row | None:
    with get_db() as conn:
        return conn.execute(
            "SELECT * FROM student_letter_requests WHERE uid = ?", (uid,)
        ).fetchone()


def approve_student_request_incharge(
    uid: str, actor: str, usage_type: str = "INSIDE_LAB"
) -> tuple[bool, str]:
    """In-charge signs the physical letter and approves on the web page."""
    row = get_student_request(uid)
    if not row:
        return False, "Request not found."
    if row["status"] != "PENDING_SIGNATURE":
        return False, f"Request is already {row['status']}."

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            """
            INSERT INTO requests (
                student_name, roll_number, phone, faculty_name, faculty_empid,
                faculty_phone, usage_type, items_json, items_summary, purpose,
                status, request_date, return_due_date,
                incharge_action_by, incharge_action_date
            ) VALUES (?,?,?,?,?,?,?,?,?,?,'APPROVED_BY_INCHARGE',?,?,?,?)
            """,
            (
                row["student_name"],
                row["roll_number"],
                row["phone"],
                row["faculty_name"],
                row["faculty_emp_id"],
                row["faculty_mobile"],
                usage_type,
                row["items_json"],
                row["items_summary"],
                row["purpose_regarding"],
                now,
                row["to_date"],
                actor,
                now,
            ),
        )
        linked_id = cur.lastrowid
        updated = conn.execute(
            """
            UPDATE student_letter_requests
            SET status = 'APPROVED_BY_INCHARGE',
                incharge_usage_type = ?, incharge_approval_date = ?, incharge_action_by = ?,
                linked_request_id = ?
            WHERE uid = ? AND status = 'PENDING_SIGNATURE'
            """,
            (usage_type, now, actor, linked_id, uid),
        )
        if updated.rowcount != 1:
            conn.rollback()
            return False, "Request status changed; refresh and retry."
        conn.commit()
    finally:
        conn.close()
    clear_cache()
    return True, "Approved and linked to the stock workflow."


def reject_student_request(uid: str, actor: str, stage: str) -> tuple[bool, str]:
    """Reject a student letter request at either approval stage."""
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if stage == "INCHARGE":
        status = "REJECTED_BY_INCHARGE"
        required = "PENDING_SIGNATURE"
        by_column, date_column = "incharge_rejection_by", "incharge_rejection_date"
    elif stage == "ASSISTANT":
        status = "REJECTED_BY_ASSISTANT"
        required = "APPROVED_BY_INCHARGE"
        by_column, date_column = "assistant_rejection_by", "assistant_rejection_date"
    else:
        return False, "Unknown rejection stage."

    with get_db() as conn:
        updated = conn.execute(
            f"UPDATE student_letter_requests SET status = ?, {by_column} = ?, "
            f"{date_column} = ? WHERE uid = ? AND status = ?",
            (status, actor, now, uid, required),
        )
        if updated.rowcount != 1:
            return False, "Request status changed; refresh and retry."
        conn.commit()
    clear_cache()
    return True, f"Request {uid} rejected."


def approve_student_request_assistant(uid: str, actor: str) -> tuple[bool, str]:
    """Assistant/technician approves and issues stock for a signed letter."""
    row = get_student_request(uid)
    if not row:
        return False, "Request not found."
    if row["status"] != "APPROVED_BY_INCHARGE":
        return False, f"Request is {row['status']}; in-charge approval is required first."

    items = json.loads(row["items_json"] or "[]")
    ok, message = issue_request(int(row["linked_request_id"]), items, actor)
    if not ok:
        return False, message

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_db() as conn:
        conn.execute(
            """
            UPDATE student_letter_requests
            SET status = 'APPROVED_BY_ASSISTANT',
                assistant_approval_date = ?, assistant_action_by = ?
            WHERE uid = ?
            """,
            (now, actor, uid),
        )
        conn.commit()
    clear_cache()
    return True, "Approved and stock issued."
