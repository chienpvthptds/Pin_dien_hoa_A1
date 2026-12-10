# -*- coding: utf-8 -*-
"""
Web Server Flask cho Hoạt động 4: Pin điện hóa (Làm bài online + Bảng điểm GV + Mã QR).
Chạy trực tiếp qua Wi-Fi lớp học hoặc triển khai miễn phí trên Render/cloud.
"""

import contextlib
import csv
import io
import json
import os
import secrets
import socket
import sqlite3
import unicodedata
from datetime import datetime
from functools import wraps
from urllib.parse import urlparse

from flask import (
    Flask,
    Response,
    jsonify,
    render_template,
    request,
    send_file,
    session,
)
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import qr_svg
import quiz_bank

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
)
app.config["JSON_AS_ASCII"] = False


def get_db_path():
    return os.environ.get("QUIZ_DB_PATH") or os.path.join(BASE_DIR, "quiz_data.db")


@contextlib.contextmanager
def get_db():
    conn = sqlite3.connect(get_db_path(), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                submitted_at TEXT NOT NULL,
                student_name TEXT NOT NULL,
                student_name_norm TEXT NOT NULL,
                student_class TEXT NOT NULL,
                student_class_norm TEXT NOT NULL,
                client_token TEXT NOT NULL,
                mode TEXT NOT NULL,
                duration_sec INTEGER NOT NULL DEFAULT 0,
                p1_correct INTEGER NOT NULL,
                p1_score REAL NOT NULL,
                p2_raw REAL NOT NULL,
                p2_score REAL NOT NULL,
                p3_correct INTEGER NOT NULL,
                p3_score REAL NOT NULL,
                total_10 REAL NOT NULL,
                p4_count INTEGER NOT NULL,
                rank_label TEXT NOT NULL,
                answers_json TEXT NOT NULL,
                grading_json TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sub_student ON submissions(student_name_norm, student_class_norm)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sub_token ON submissions(client_token)"
        )
        defaults = {
            "quiz_open": "1",
            "allow_review": "1",
            "max_attempts": "1",
            "timer_seconds": "720",
            "teacher_pin": os.environ.get("TEACHER_PIN", "2026"),
            "flask_secret": os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(24),
        }
        for k, v in defaults.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, str(v))
            )
        conn.commit()
        row = conn.execute(
            "SELECT value FROM settings WHERE key = 'flask_secret'"
        ).fetchone()
        if row:
            app.secret_key = os.environ.get("FLASK_SECRET_KEY") or row["value"]


def get_settings_dict(conn):
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    d = {r["key"]: r["value"] for r in rows}
    return {
        "quiz_open": d.get("quiz_open", "1") == "1",
        "allow_review": d.get("allow_review", "1") == "1",
        "max_attempts": int(d.get("max_attempts", "1") or 1),
        "timer_seconds": int(d.get("timer_seconds", "720") or 720),
        "teacher_pin": os.environ.get("TEACHER_PIN") or d.get("teacher_pin", "2026"),
    }


def norm_text(s):
    txt = " ".join(str(s or "").strip().lower().split())
    txt = txt.replace("đ", "d")
    txt = unicodedata.normalize("NFKD", txt)
    return "".join(ch for ch in txt if not unicodedata.combining(ch))


def detect_lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.6)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return "127.0.0.1"


def get_join_url():
    """Nếu đang chạy trên localhost/LAN thì tự gắn IP Wi-Fi LAN để điện thoại quét QR vào được ngay."""
    parsed = urlparse(request.host_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port
    if host in ("127.0.0.1", "localhost", "0.0.0.0"):
        lan_ip = detect_lan_ip()
        scheme = parsed.scheme or "http"
        port_part = f":{port}" if port else ""
        return f"{scheme}://{lan_ip}{port_part}/"
    return request.host_url.rstrip("/") + "/"


def require_teacher(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("teacher_authed"):
            return jsonify({"ok": False, "error": "Yêu cầu đăng nhập giáo viên."}), 401
        return fn(*args, **kwargs)
    return wrapper


def count_attempts(conn, name_norm, class_norm, client_token):
    rows = conn.execute(
        """
        SELECT id, submitted_at, student_name, student_class, mode, duration_sec,
               p1_correct, p1_score, p2_raw, p2_score, p3_correct, p3_score,
               total_10, p4_count, rank_label, answers_json, grading_json
        FROM submissions
        WHERE (student_name_norm = ? AND student_class_norm = ?)
           OR (client_token != '' AND client_token = ?)
        ORDER BY id DESC
        """,
        (name_norm, class_norm, client_token),
    ).fetchall()
    return len(rows), (rows[0] if rows else None)


def row_to_public_result(row, allow_review):
    grading = json.loads(row["grading_json"])
    answers = json.loads(row["answers_json"])
    payload = {
        "id": row["id"],
        "submitted_at": row["submitted_at"],
        "student_name": row["student_name"],
        "student_class": row["student_class"],
        "mode": row["mode"],
        "duration_sec": row["duration_sec"],
        "p1_correct": row["p1_correct"],
        "p1_score": row["p1_score"],
        "p2_raw": row["p2_raw"],
        "p2_score": row["p2_score"],
        "p3_correct": row["p3_correct"],
        "p3_score": row["p3_score"],
        "total_10": row["total_10"],
        "p4_count": row["p4_count"],
        "rank_label": row["rank_label"],
        "allow_review": allow_review,
    }
    if allow_review:
        payload["answers"] = answers
        payload["review"] = quiz_bank.get_review_payload(grading)
    return payload


# ==============================================================================
# ROUTES HỌC SINH
# ==============================================================================

@app.route("/")
def student_page():
    return render_template("student.html")


@app.route("/api/config")
def api_config():
    with get_db() as conn:
        st = get_settings_dict(conn)
    return jsonify(
        {
            "ok": True,
            "quiz_open": st["quiz_open"],
            "allow_review": st["allow_review"],
            "max_attempts": st["max_attempts"],
            "timer_seconds": st["timer_seconds"],
            "reference_data": quiz_bank.REFERENCE_DATA,
        }
    )


@app.route("/api/quiz")
def api_quiz():
    return jsonify(
        {
            "ok": True,
            "quiz": quiz_bank.get_public_quiz(),
            "reference_data": quiz_bank.REFERENCE_DATA,
        }
    )


@app.route("/api/check_start", methods=["POST"])
def api_check_start():
    data = request.get_json(silent=True) or {}
    name = " ".join(str(data.get("student_name", "")).strip().split())
    cls = " ".join(str(data.get("student_class", "")).strip().split())
    token = str(data.get("client_token", "")).strip()[:80]

    if not name or not cls:
        return jsonify({"ok": False, "error": "Vui lòng nhập đầy đủ Họ tên và Lớp."}), 400

    with get_db() as conn:
        st = get_settings_dict(conn)
        cnt, latest = count_attempts(conn, norm_text(name), norm_text(cls), token)

    if not st["quiz_open"]:
        resp = {
            "ok": False,
            "code": "QUIZ_CLOSED",
            "error": "Phòng làm bài hiện đang tạm đóng. Vui lòng đợi giáo viên mở phòng!",
        }
        if latest:
            resp["latest_submission"] = row_to_public_result(latest, st["allow_review"])
        return jsonify(resp), 403

    if st["max_attempts"] > 0 and cnt >= st["max_attempts"]:
        return jsonify(
            {
                "ok": False,
                "code": "ATTEMPT_LIMIT",
                "error": f"Bạn đã hết lượt làm bài ({cnt}/{st['max_attempts']} lượt). Hệ thống hiển thị kết quả đã nộp.",
                "latest_submission": row_to_public_result(latest, st["allow_review"]) if latest else None,
            }
        ), 409

    return jsonify(
        {
            "ok": True,
            "student_name": name,
            "student_class": cls,
            "attempts_used": cnt,
            "max_attempts": st["max_attempts"],
            "timer_seconds": st["timer_seconds"],
        }
    )


@app.route("/api/submit", methods=["POST"])
def api_submit():
    data = request.get_json(silent=True) or {}
    name = " ".join(str(data.get("student_name", "")).strip().split())
    cls = " ".join(str(data.get("student_class", "")).strip().split())
    token = str(data.get("client_token", "")).strip()[:80] or secrets.token_hex(12)
    mode = data.get("mode", "advanced")
    if mode not in ("basic", "advanced"):
        mode = "advanced"
    try:
        duration_sec = max(0, int(data.get("duration_sec", 0) or 0))
    except (TypeError, ValueError):
        duration_sec = 0
    answers = data.get("answers") if isinstance(data.get("answers"), dict) else {}

    if not name or not cls:
        return jsonify({"ok": False, "error": "Thiếu Họ tên hoặc Lớp."}), 400

    with get_db() as conn:
        st = get_settings_dict(conn)
        if not st["quiz_open"]:
            return jsonify(
                {
                    "ok": False,
                    "code": "QUIZ_CLOSED",
                    "error": "Phòng làm bài đã đóng nên không thể nộp bài mới.",
                }
            ), 403

        cnt, latest = count_attempts(conn, norm_text(name), norm_text(cls), token)
        if st["max_attempts"] > 0 and cnt >= st["max_attempts"]:
            return jsonify(
                {
                    "ok": False,
                    "code": "ATTEMPT_LIMIT",
                    "error": f"Bạn đã đạt giới hạn {st['max_attempts']} lượt nộp bài.",
                    "latest_submission": row_to_public_result(latest, st["allow_review"]) if latest else None,
                }
            ), 409

        graded = quiz_bank.grade_submission(answers, mode=mode)
        submitted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = conn.execute(
            """
            INSERT INTO submissions (
                submitted_at, student_name, student_name_norm,
                student_class, student_class_norm, client_token,
                mode, duration_sec,
                p1_correct, p1_score, p2_raw, p2_score,
                p3_correct, p3_score, total_10, p4_count, rank_label,
                answers_json, grading_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                submitted_at,
                name,
                norm_text(name),
                cls,
                norm_text(cls),
                token,
                mode,
                duration_sec,
                graded["p1_correct"],
                graded["p1_score"],
                graded["p2_raw"],
                graded["p2_score"],
                graded["p3_correct"],
                graded["p3_score"],
                graded["total_10"],
                graded["p4_count"],
                graded["rank_label"],
                json.dumps(answers, ensure_ascii=False),
                json.dumps(graded, ensure_ascii=False),
            ),
        )
        conn.commit()
        sub_id = cur.lastrowid
        row = conn.execute("SELECT * FROM submissions WHERE id = ?", (sub_id,)).fetchone()

    return jsonify({"ok": True, "submission": row_to_public_result(row, st["allow_review"])})


@app.route("/api/result/<int:sub_id>")
def api_result(sub_id):
    token = str(request.args.get("token", "")).strip()
    if not token:
        return jsonify({"ok": False, "error": "Thiếu mã xác thực bài làm."}), 403
    with get_db() as conn:
        st = get_settings_dict(conn)
        row = conn.execute(
            "SELECT * FROM submissions WHERE id = ? AND client_token = ?",
            (sub_id, token),
        ).fetchone()
    if not row:
        return jsonify({"ok": False, "error": "Không tìm thấy bài làm."}), 404
    return jsonify({"ok": True, "submission": row_to_public_result(row, st["allow_review"])})


# ==============================================================================
# ROUTES GIÁO VIÊN
# ==============================================================================

@app.route("/teacher")
def teacher_page():
    return render_template("teacher.html")


@app.route("/api/teacher/status")
def api_teacher_status():
    return jsonify({"ok": True, "authed": bool(session.get("teacher_authed"))})


@app.route("/api/teacher/login", methods=["POST"])
def api_teacher_login():
    data = request.get_json(silent=True) or {}
    pin = str(data.get("pin", "")).strip()
    with get_db() as conn:
        st = get_settings_dict(conn)
    if pin != st["teacher_pin"]:
        return jsonify({"ok": False, "error": "Mã PIN giáo viên không đúng."}), 401
    session["teacher_authed"] = True
    return jsonify({"ok": True})


@app.route("/api/teacher/logout", methods=["POST"])
def api_teacher_logout():
    session.pop("teacher_authed", None)
    return jsonify({"ok": True})


def compute_question_analytics(rows):
    """Tính tỉ lệ làm đúng theo từng câu & từng ý Đúng/Sai."""
    total = len(rows)
    stats = []

    q_meta = []
    for q in quiz_bank.QUIZ_DATA["part1"]:
        q_meta.append((q["id"], q["short"], "Phần I", False))
    for q in quiz_bank.QUIZ_DATA["part2"]:
        q_meta.append((q["id"], q["short"], "Phần II", False))
    for q in quiz_bank.QUIZ_DATA["part3"]:
        q_meta.append((q["id"], q["short"], "Phần III", False))
    for q in quiz_bank.QUIZ_DATA["part4"]:
        q_meta.append((q["id"], q["short"], "Phần IV ★", True))

    parsed_rows = [(r["mode"], json.loads(r["grading_json"])) for r in rows]

    for q_id, short, part_name, is_adv in q_meta:
        attempted = 0
        correct_full = 0
        for mode, gr in parsed_rows:
            if is_adv and mode != "advanced":
                continue
            attempted += 1
            by_q = gr.get("by_q", {}).get(q_id, {})
            if by_q.get("status") == "correct":
                correct_full += 1
        pct = round((correct_full * 100.0 / attempted), 1) if attempted > 0 else 0.0
        stats.append(
            {
                "id": q_id,
                "short": short,
                "part": part_name,
                "attempted": attempted,
                "correct": correct_full,
                "pct": pct,
                "low": attempted > 0 and pct < 50.0,
            }
        )
    return stats


@app.route("/api/teacher/dashboard")
@require_teacher
def api_teacher_dashboard():
    with get_db() as conn:
        st = get_settings_dict(conn)
        rows = conn.execute(
            "SELECT * FROM submissions ORDER BY id DESC"
        ).fetchall()

    subs = []
    for r in rows:
        subs.append(
            {
                "id": r["id"],
                "submitted_at": r["submitted_at"],
                "student_name": r["student_name"],
                "student_class": r["student_class"],
                "mode": r["mode"],
                "duration_sec": r["duration_sec"],
                "p1_correct": r["p1_correct"],
                "p1_score": r["p1_score"],
                "p2_raw": r["p2_raw"],
                "p2_score": r["p2_score"],
                "p3_correct": r["p3_correct"],
                "p3_score": r["p3_score"],
                "total_10": r["total_10"],
                "p4_count": r["p4_count"],
                "rank_label": r["rank_label"],
            }
        )

    total_count = len(rows)
    avg_10 = round(sum(r["total_10"] for r in rows) / total_count, 2) if total_count else 0.0
    max_10 = max((r["total_10"] for r in rows), default=0.0)
    adv_rows = [r for r in rows if r["mode"] == "advanced"]
    star_perfect = sum(1 for r in adv_rows if r["p4_count"] == 2)

    return jsonify(
        {
            "ok": True,
            "join_url": get_join_url(),
            "settings": {
                "quiz_open": st["quiz_open"],
                "allow_review": st["allow_review"],
                "max_attempts": st["max_attempts"],
                "timer_seconds": st["timer_seconds"],
            },
            "kpi": {
                "total_count": total_count,
                "avg_10": avg_10,
                "max_10": max_10,
                "adv_count": len(adv_rows),
                "star_perfect": star_perfect,
            },
            "analytics": compute_question_analytics(rows),
            "submissions": subs,
        }
    )


@app.route("/api/teacher/settings", methods=["POST"])
@require_teacher
def api_teacher_settings():
    data = request.get_json(silent=True) or {}
    updates = {}
    if "quiz_open" in data:
        updates["quiz_open"] = "1" if bool(data["quiz_open"]) else "0"
    if "allow_review" in data:
        updates["allow_review"] = "1" if bool(data["allow_review"]) else "0"
    if "max_attempts" in data:
        try:
            updates["max_attempts"] = str(max(0, int(data["max_attempts"])))
        except (TypeError, ValueError):
            pass
    if "timer_seconds" in data:
        try:
            updates["timer_seconds"] = str(max(0, int(data["timer_seconds"])))
        except (TypeError, ValueError):
            pass
    if "new_pin" in data:
        npin = str(data["new_pin"]).strip()
        if len(npin) >= 4:
            updates["teacher_pin"] = npin

    with get_db() as conn:
        for k, v in updates.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )
        conn.commit()
        st = get_settings_dict(conn)
    return jsonify(
        {
            "ok": True,
            "settings": {
                "quiz_open": st["quiz_open"],
                "allow_review": st["allow_review"],
                "max_attempts": st["max_attempts"],
                "timer_seconds": st["timer_seconds"],
            },
        }
    )


@app.route("/api/teacher/submission/<int:sub_id>")
@require_teacher
def api_teacher_submission(sub_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM submissions WHERE id = ?", (sub_id,)).fetchone()
    if not row:
        return jsonify({"ok": False, "error": "Không tìm thấy bài nộp."}), 404
    return jsonify({"ok": True, "submission": row_to_public_result(row, allow_review=True)})


@app.route("/api/teacher/submission/<int:sub_id>", methods=["DELETE"])
@require_teacher
def api_teacher_delete_submission(sub_id):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM submissions WHERE id = ?", (sub_id,))
        conn.commit()
    return jsonify({"ok": cur.rowcount > 0})


@app.route("/api/teacher/clear", methods=["POST"])
@require_teacher
def api_teacher_clear():
    with get_db() as conn:
        conn.execute("DELETE FROM submissions")
        conn.commit()
    return jsonify({"ok": True})


@app.route("/api/teacher/answer_key")
@require_teacher
def api_teacher_answer_key():
    return jsonify(
        {
            "ok": True,
            "quiz": quiz_bank.QUIZ_DATA,
            "reference_data": quiz_bank.REFERENCE_DATA,
        }
    )


@app.route("/api/teacher/export.xlsx")
@require_teacher
def api_teacher_export_xlsx():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM submissions ORDER BY id ASC").fetchall()

    wb = Workbook()
    ws = wb.active
    ws.title = "Bang diem hoc sinh"

    hdr_fill = PatternFill("solid", fgColor="0F294A")
    hdr_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Segoe UI", size=10.5)
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    headers = [
        "STT",
        "Thời gian nộp",
        "Họ và tên",
        "Lớp",
        "Mức độ",
        "Thời gian làm (giây)",
        "Phần I (câu đúng)",
        "Điểm Phần I",
        "Phần II (THPT QG)",
        "Điểm Phần II",
        "Phần III (câu đúng)",
        "Điểm Phần III",
        "Tổng điểm (thang 10)",
        "Phần IV ★ (số câu đạt)",
        "Xếp loại",
    ]
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[1].height = 28

    for idx, r in enumerate(rows, start=1):
        mode_lbl = "Nâng cao ★" if r["mode"] == "advanced" else "Cơ bản"
        row_vals = [
            idx,
            r["submitted_at"],
            r["student_name"],
            r["student_class"],
            mode_lbl,
            r["duration_sec"],
            r["p1_correct"],
            r["p1_score"],
            r["p2_raw"],
            r["p2_score"],
            r["p3_correct"],
            r["p3_score"],
            r["total_10"],
            r["p4_count"] if r["mode"] == "advanced" else "-",
            r["rank_label"],
        ]
        ws.append(row_vals)
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=idx + 1, column=col_idx)
            c.font = body_font
            c.border = border
            c.alignment = Alignment(
                horizontal="left" if col_idx == 3 else "center", vertical="center"
            )

    widths = [6, 20, 26, 10, 14, 16, 15, 13, 16, 13, 16, 14, 18, 18, 16]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # Sheet 2: Thống kê câu hay sai
    ws2 = wb.create_sheet("Thong ke cau hoi")
    stats = compute_question_analytics(rows)
    h2 = ["Câu", "Phần", "Số lượt làm", "Số lượt đúng hoàn toàn", "Tỉ lệ đúng (%)", "Lưu ý chữa bài"]
    ws2.append(h2)
    for col_idx in range(1, len(h2) + 1):
        cell = ws2.cell(row=1, column=col_idx)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    for idx, st in enumerate(stats, start=2):
        ws2.append(
            [
                st["short"],
                st["part"],
                st["attempted"],
                st["correct"],
                st["pct"],
                "Cần chữa kĩ (<50%)" if st["low"] else "Đạt",
            ]
        )
        for col_idx in range(1, len(h2) + 1):
            c = ws2.cell(row=idx, column=col_idx)
            c.font = body_font
            c.border = border
            c.alignment = Alignment(horizontal="center", vertical="center")
    for i, w in enumerate([10, 14, 14, 22, 16, 22], start=1):
        ws2.column_dimensions[get_column_letter(i)].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    fname = f"Bang_Diem_Pin_Dien_Hoa_HD4_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    return send_file(
        buf,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=fname,
    )


@app.route("/api/teacher/export.csv")
@require_teacher
def api_teacher_export_csv():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM submissions ORDER BY id ASC").fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "STT",
            "Thoi gian nop",
            "Ho va ten",
            "Lop",
            "Muc do",
            "Thoi gian lam (s)",
            "Phan I (dung)",
            "Diem Phan I",
            "Phan II (THPT QG)",
            "Diem Phan II",
            "Phan III (dung)",
            "Diem Phan III",
            "Tong diem (10)",
            "Phan IV (*)",
            "Xep loai",
        ]
    )
    for idx, r in enumerate(rows, start=1):
        writer.writerow(
            [
                idx,
                r["submitted_at"],
                r["student_name"],
                r["student_class"],
                "Nang cao" if r["mode"] == "advanced" else "Co ban",
                r["duration_sec"],
                r["p1_correct"],
                r["p1_score"],
                r["p2_raw"],
                r["p2_score"],
                r["p3_correct"],
                r["p3_score"],
                r["total_10"],
                r["p4_count"] if r["mode"] == "advanced" else "-",
                r["rank_label"],
            ]
        )

    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    fname = f"Bang_Diem_Pin_Dien_Hoa_HD4_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
    return Response(
        csv_bytes,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.route("/api/qr.svg")
def api_qr_svg():
    target = get_join_url()
    svg = qr_svg.make_qr_svg(target, box_size=8, border=4)
    return Response(svg, mimetype="image/svg+xml")


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    lan_ip = detect_lan_ip()
    print("=" * 64)
    print("  APP TRAC NGHIEM ONLINE - HOAT DONG 4: PIN DIEN HOA")
    print(f"  Hoc sinh lam bai (Wi-Fi LAN): http://{lan_ip}:{port}/")
    print(f"  Bang dieu khien Giao vien  : http://127.0.0.1:{port}/teacher")
    print("  Ma PIN Giao vien mac dinh   : 2026 (doi qua bien moi truong TEACHER_PIN)")
    print("=" * 64)
    app.run(host="0.0.0.0", port=port, debug=False)
