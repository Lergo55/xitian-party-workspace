# -*- coding: utf-8 -*-
"""喜甜派对布置 · 管理工作台 — NAS 独立全功能版后端（V13）
Flask + Waitress + SQLite，提供与 WorkBuddy 云端一致的数据接口，数据全部落本地。
"""
import base64
import json
import os
import re
import sqlite3
import threading
import time
import uuid

from flask import Flask, jsonify, request, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(BASE_DIR, "data"))
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
DB_PATH = os.path.join(DATA_DIR, "xitian.db")
IMPORT_FILE = os.path.join(DATA_DIR, "import.json")
APP_VERSION = "V17"

app = Flask(__name__, static_folder="static", static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # base64 图片上限
_DB_LOCK = threading.Lock()

# ---------------------------------------------------------------- schema
ORDERS_SCHEMA = {
    "id": "9lxt8l7oZiwhfN3G8ZBFvo",
    "title": "喜甜派对·订单表",
    "properties": [
        {"id": "jIkgQpG8", "name": "客户姓名", "type": "text"},
        {"id": "qlFtDkdf", "name": "联系电话", "type": "phone_number"},
        {"id": "ecEJT9dm", "name": "客户来源", "type": "select", "config": {"options": [
            {"id": "a1x2h3s2026party", "text": "小红书"}, {"id": "b4d5o6u2026party", "text": "抖音"},
            {"id": "c7w8e9i2026party", "text": "微信"}, {"id": "d1p2e3n2026party", "text": "朋友介绍"},
            {"id": "e4s5h6o2026party", "text": "线下门店"}, {"id": "f7q8i9t2026party", "text": "其他"}]}},
        {"id": "86PqX3je", "name": "布置内容", "type": "multi_select", "config": {"options": [
            {"id": "g1e2n3g2026party", "text": "订婚宴"}, {"id": "h4b5i6r2026party", "text": "生日派对"},
            {"id": "i7b8a9b2026party", "text": "宝宝周岁宴"}, {"id": "j1p2r3o2026party", "text": "求婚布置"},
            {"id": "k4w5e6d2026party", "text": "婚房布置"}, {"id": "l7b8a9l2026party", "text": "气球花束"},
            {"id": "m1t2r3u2026party", "text": "后备箱惊喜"}, {"id": "n4c5u6s2026party", "text": "私人订制"},
            {"id": "o1d2a3n2026party", "text": "答谢宴"}]}},
        {"id": "D17FJ4Qk", "name": "布置风格", "type": "text"},
        {"id": "T9kQMa5z", "name": "布置日期", "type": "date"},
        {"id": "IuybHp6N", "name": "订单状态", "type": "select", "config": {"options": [
            {"id": "o1t2a3l2026party", "text": "待沟通"}, {"id": "p4q5u6o2026party", "text": "已报价"},
            {"id": "q7d8e9p2026party", "text": "已收定金"}, {"id": "r1d2o3n2026party", "text": "布置完成"},
            {"id": "s4s5e6t2026party", "text": "已结算"}, {"id": "t7c8a9n2026party", "text": "已取消"}]}},
        {"id": "xJFbgJ3h", "name": "报价", "type": "currency"},
        {"id": "wRLqWH9J", "name": "是否已收定金", "type": "checkbox"},
        {"id": "roTHTG7X", "name": "定金金额", "type": "currency"},
        {"id": "IymDPKnC", "name": "定价金额", "type": "currency"},
        {"id": "4dXg4VRj", "name": "是否需出城费", "type": "checkbox"},
        {"id": "3GGVIC2q", "name": "出城费金额", "type": "currency"},
        {"id": "ehYUqAJJ", "name": "出城车辆车牌", "type": "text"},
        {"id": "Fk38OT8x", "name": "参考图", "type": "image"},
        {"id": "jZNRR9wa", "name": "备注", "type": "text"},
        {"id": "ZpOTnacK", "name": "布置地点", "type": "text"},
    ],
}
EXPENSES_SCHEMA = {
    "id": "119pfhf6ZrGUoZaqRE4GEK",
    "title": "喜甜派对·支出记录",
    "properties": [
        {"id": "lhWHNFFM", "name": "支出项目", "type": "text"},
        {"id": "mjCRXo99", "name": "支出类别", "type": "select", "config": {"options": [
            {"id": "u1m2a3t2026party", "text": "物料采购"}, {"id": "v4l5a6b2026party", "text": "人工成本"},
            {"id": "w7t8r9a2026party", "text": "交通运输"}, {"id": "x1v2e3n2026party", "text": "场地费用"},
            {"id": "y4o5t6h2026party", "text": "其他"}]}},
        {"id": "6Gava0WP", "name": "金额", "type": "currency"},
        {"id": "mMV43OiN", "name": "日期", "type": "date"},
        {"id": "JKBrwRKF", "name": "备注", "type": "text"},
    ],
}
SCHEMAS = {"orders": ORDERS_SCHEMA, "expenses": EXPENSES_SCHEMA}
FIELD_TYPES = {db: {p["name"]: p["type"] for p in s["properties"]} for db, s in SCHEMAS.items()}
OPTION_TEXT = {}
for _db, _schema in SCHEMAS.items():
    for _p in _schema["properties"]:
        for _o in (_p.get("config") or {}).get("options", []):
            OPTION_TEXT[(_db, _p["name"], _o["id"])] = _o["text"]

# ---------------------------------------------------------------- db helpers
def connect():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    with _DB_LOCK:
        conn = connect()
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS records ("
                "id TEXT PRIMARY KEY, db TEXT NOT NULL, data TEXT NOT NULL, created REAL NOT NULL)"
            )
            conn.execute("CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT)")
            conn.commit()
        finally:
            conn.close()


def get_rev():
    conn = connect()
    try:
        row = conn.execute("SELECT value FROM kv WHERE key='rev'").fetchone()
        return int(row["value"]) if row else 0
    finally:
        conn.close()


def _bump_rev_in_conn(conn):
    row = conn.execute("SELECT value FROM kv WHERE key='rev'").fetchone()
    rev = (int(row["value"]) if row else 0) + 1
    conn.execute(
        "INSERT INTO kv (key, value) VALUES ('rev', ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (str(rev),),
    )
    return rev


def new_id():
    return uuid.uuid4().hex[:22]


def opt_text(db, field, value):
    return OPTION_TEXT.get((db, field, value), value)


def resolve_value(db, name, prop_val):
    """把写入侧 PropertyValue（oneof）转成展示侧 FieldValue。

    返回 (valid, value):
      - valid=False 表示未知字段或非法格式，应忽略；
      - valid=True 且 value is None 表示显式清空该字段。
    """
    ftype = FIELD_TYPES[db].get(name)
    if not ftype or not isinstance(prop_val, dict) or len(prop_val) != 1:
        return False, None
    (_, val), = prop_val.items()

    if ftype == "checkbox":
        return True, bool(val)
    if ftype == "multi_select":
        if val is None:
            return True, []
        items = val if isinstance(val, list) else [val]
        return True, [opt_text(db, name, str(x)) for x in items if str(x).strip()]
    if ftype == "image":
        if isinstance(val, dict):
            return True, val.get("images") or []
        return True, []
    if val is None:
        return True, None
    if ftype in ("currency", "number"):
        if isinstance(val, str) and val.strip() == "":
            return True, None
        try:
            num = float(val)
            return True, round(num, 2)
        except (TypeError, ValueError):
            return True, None
    s = str(val).strip()
    if s == "":
        return True, None
    if ftype == "select":
        return True, opt_text(db, name, s)
    if ftype == "date":
        return True, s[:10]
    return True, s


def row_to_record(row):
    data = json.loads(row["data"])
    data["_id"] = row["id"]
    return data


# ---------------------------------------------------------------- seed & import
SAMPLE_ORDERS = [
    {"客户姓名": "【示例】林女士", "联系电话": "13800000001", "客户来源": "小红书", "布置内容": ["订婚宴"],
     "布置风格": "柔雾香槟法式", "布置日期": "2026-12-20", "订单状态": "已收定金", "报价": 1099,
     "是否已收定金": True, "定金金额": 500, "是否需出城费": True, "出城费金额": 300,
     "出城车辆车牌": "粤A·88210", "布置地点": "香格里拉大酒店3楼宴会厅",
     "备注": "总价 ¥1,399（含出城费 ¥300），已收定金 ¥500，待收尾款 ¥899"},
    {"客户姓名": "【示例】陈先生", "联系电话": "13800000002", "客户来源": "抖音", "布置内容": ["生日派对", "气球花束"],
     "布置风格": "奶油复古系", "布置日期": "2026-12-22", "订单状态": "待沟通", "报价": 2600,
     "是否已收定金": False, "是否需出城费": False, "备注": "意向单示例：不计入实收与净利润"},
    {"客户姓名": "【示例】周女士", "联系电话": "13800000003", "客户来源": "微信", "布置内容": ["宝宝周岁宴"],
     "布置风格": "森系奶油白", "布置日期": "2026-12-12", "订单状态": "布置完成", "报价": 4200,
     "是否已收定金": True, "定金金额": 1000, "是否需出城费": True, "出城费金额": 300,
     "出城车辆车牌": "粤A·12345", "备注": "标记布置完成即视为尾款收清，实收 ¥4,500"},
    {"客户姓名": "【示例】许先生", "联系电话": "13800000004", "客户来源": "朋友介绍", "布置内容": ["求婚布置"],
     "布置风格": "烛光香槟玫瑰", "布置日期": "2026-11-28", "订单状态": "已结算", "报价": 5800,
     "是否已收定金": True, "定金金额": 2000, "是否需出城费": False},
]
SAMPLE_EXPENSES = [
    {"支出项目": "【示例】进口乳胶气球与纱幔采购", "支出类别": "物料采购", "金额": 680, "日期": "2026-12-10"},
    {"支出项目": "【示例】鲜花与香槟玫瑰花材", "支出类别": "物料采购", "金额": 920, "日期": "2026-12-11"},
    {"支出项目": "【示例】出城货拉拉与油费", "支出类别": "交通运输", "金额": 220, "日期": "2026-11-28"},
]


def import_json_if_present():
    """data/import.json 存在时导入（在线版导出的备份格式），导入后改名防止重复。"""
    if not os.path.exists(IMPORT_FILE):
        return
    try:
        with open(IMPORT_FILE, encoding="utf-8") as f:
            payload = json.load(f)
        count = 0
        with _DB_LOCK:
            conn = connect()
            try:
                now = time.time()
                for db, key in (("orders", "orders"), ("expenses", "expenses")):
                    for row in payload.get(key) or []:
                        if not isinstance(row, dict):
                            continue
                        rid = row.get("_id") or new_id()
                        data = {k: v for k, v in row.items() if k != "_id"}
                        conn.execute(
                            "INSERT OR REPLACE INTO records (id, db, data, created) VALUES (?,?,?,?)",
                            (rid, db, json.dumps(data, ensure_ascii=False), now),
                        )
                        count += 1
                conn.execute(
                    "INSERT INTO kv (key, value) VALUES ('seeded', '1') "
                    "ON CONFLICT(key) DO UPDATE SET value='1'"
                )
                _bump_rev_in_conn(conn)
                conn.commit()
            finally:
                conn.close()
        os.rename(IMPORT_FILE, IMPORT_FILE + ".done")
        print("[import] 已导入 %d 条记录" % count)
    except Exception as exc:  # noqa: BLE001
        print("[import] 导入失败: %s" % exc)


def seed_if_empty():
    """仅首次全新初始化时写入示例数据；用户清空后重启容器不再复活示例。"""
    with _DB_LOCK:
        conn = connect()
        try:
            seeded = conn.execute("SELECT value FROM kv WHERE key='seeded'").fetchone()
            if seeded and seeded["value"] == "1":
                return
            n = conn.execute("SELECT COUNT(*) AS c FROM records").fetchone()["c"]
            if n > 0:
                conn.execute(
                    "INSERT INTO kv (key, value) VALUES ('seeded', '1') "
                    "ON CONFLICT(key) DO UPDATE SET value='1'"
                )
                conn.commit()
                return
            now = time.time()
            for o in SAMPLE_ORDERS:
                conn.execute(
                    "INSERT OR REPLACE INTO records (id, db, data, created) VALUES (?,?,?,?)",
                    (new_id(), "orders", json.dumps(o, ensure_ascii=False), now),
                )
            for e in SAMPLE_EXPENSES:
                conn.execute(
                    "INSERT OR REPLACE INTO records (id, db, data, created) VALUES (?,?,?,?)",
                    (new_id(), "expenses", json.dumps(e, ensure_ascii=False), now),
                )
            conn.execute(
                "INSERT INTO kv (key, value) VALUES ('seeded', '1') "
                "ON CONFLICT(key) DO UPDATE SET value='1'"
            )
            _bump_rev_in_conn(conn)
            conn.commit()
            print("[seed] 已写入初始示例数据")
        finally:
            conn.close()


# ---------------------------------------------------------------- routes
@app.route("/")
def index():
    resp = send_from_directory(app.static_folder, "index.html")
    resp.headers["Cache-Control"] = "no-cache, must-revalidate"
    return resp


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)


@app.route("/api/health")
def api_health():
    return jsonify({"ok": True, "version": APP_VERSION, "rev": get_rev()})


@app.route("/api/rev")
def api_rev():
    return jsonify({"rev": get_rev()})


@app.route("/api/schema/<db>")
def api_schema(db):
    schema = SCHEMAS.get(db)
    if not schema:
        return jsonify({"error": "unknown db"}), 404
    return jsonify(schema)


@app.route("/api/records/<db>", methods=["GET"])
def api_query(db):
    if db not in SCHEMAS:
        return jsonify({"error": "unknown db"}), 404
    sort_field = request.args.get("sort") or ""
    direction = request.args.get("dir") or "descending"
    try:
        page_size = max(1, min(int(request.args.get("pageSize") or 50), 200))
    except ValueError:
        page_size = 50
    start_cursor = request.args.get("startCursor")

    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM records WHERE db=? ORDER BY created DESC", (db,)).fetchall()
    finally:
        conn.close()
    records = [row_to_record(r) for r in rows]

    if sort_field:
        ftype = FIELD_TYPES[db].get(sort_field, "text")
        non_empty = []
        empty = []
        for rec in records:
            v = rec.get(sort_field)
            if v is None or v == "":
                empty.append(rec)
            else:
                non_empty.append(rec)

        def sort_key(r):
            v = r.get(sort_field)
            if ftype in ("currency", "number"):
                try:
                    return float(v)
                except (TypeError, ValueError):
                    return 0.0
            return str(v)

        non_empty.sort(key=sort_key, reverse=(direction == "descending"))
        records = non_empty + empty

    start = 0
    if start_cursor:
        for i, rec in enumerate(records):
            if rec["_id"] == start_cursor:
                start = i + 1
                break
    page = records[start:start + page_size]
    has_more = (start + page_size) < len(records)
    return jsonify({
        "results": page,
        "nextCursor": page[-1]["_id"] if (has_more and page) else None,
        "hasMore": has_more,
    })


@app.route("/api/records/<db>/<rid>", methods=["GET"])
def api_get_record(db, rid):
    if db not in SCHEMAS:
        return jsonify({"error": "unknown db"}), 404
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM records WHERE db=? AND id=?", (db, rid)).fetchone()
    finally:
        conn.close()
    if not row:
        return jsonify({"error": "not found"}), 404
    return jsonify({"result": row_to_record(row)})


@app.route("/api/records/<db>", methods=["POST"])
def api_add_record(db):
    if db not in SCHEMAS:
        return jsonify({"error": "unknown db"}), 404
    props = (request.get_json(force=True, silent=True) or {}).get("properties") or {}
    data = {}
    for name, val in props.items():
        valid, resolved = resolve_value(db, name, val)
        if valid and resolved is not None:
            data[name] = resolved
    rid = new_id()
    with _DB_LOCK:
        conn = connect()
        try:
            conn.execute(
                "INSERT OR REPLACE INTO records (id, db, data, created) VALUES (?,?,?,?)",
                (rid, db, json.dumps(data, ensure_ascii=False), time.time()),
            )
            rev = _bump_rev_in_conn(conn)
            conn.commit()
        finally:
            conn.close()
    return jsonify({"id": rid, "rev": rev})


@app.route("/api/records/<db>/<rid>", methods=["PATCH"])
def api_update_record(db, rid):
    if db not in SCHEMAS:
        return jsonify({"error": "unknown db"}), 404
    props = (request.get_json(force=True, silent=True) or {}).get("properties") or {}
    with _DB_LOCK:
        conn = connect()
        try:
            row = conn.execute("SELECT * FROM records WHERE db=? AND id=?", (db, rid)).fetchone()
            if not row:
                return jsonify({"error": "not found"}), 404
            data = json.loads(row["data"])
            for name, val in props.items():
                valid, resolved = resolve_value(db, name, val)
                if not valid:
                    continue
                if resolved is None:
                    data.pop(name, None)
                else:
                    data[name] = resolved
            conn.execute("UPDATE records SET data=? WHERE id=?", (json.dumps(data, ensure_ascii=False), rid))
            rev = _bump_rev_in_conn(conn)
            conn.commit()
        finally:
            conn.close()
    return jsonify({"id": rid, "rev": rev})


@app.route("/api/records/<db>/<rid>", methods=["DELETE"])
def api_delete_record(db, rid):
    if db not in SCHEMAS:
        return jsonify({"error": "unknown db"}), 404
    with _DB_LOCK:
        conn = connect()
        try:
            conn.execute("DELETE FROM records WHERE db=? AND id=?", (db, rid))
            rev = _bump_rev_in_conn(conn)
            conn.commit()
        finally:
            conn.close()
    return jsonify({"rev": rev})


ALLOWED_EXT = {
    "image/png": ".png", "image/jpeg": ".jpg", "image/jpg": ".jpg",
    "image/gif": ".gif", "image/webp": ".webp", "image/bmp": ".bmp",
    "image/heic": ".heic", "image/heif": ".heif", "image/tiff": ".tiff",
}
ALLOWED_EXT_SET = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".heic", ".heif", ".tiff"}


@app.route("/api/upload", methods=["POST"])
def api_upload():
    body = request.get_json(force=True, silent=True) or {}
    b64 = body.get("data") or ""
    content_type = (body.get("contentType") or "").lower().split(";")[0].strip()
    file_name = body.get("fileName") or "image.jpg"
    if not b64:
        return jsonify({"error": "empty data"}), 400
    ext = ALLOWED_EXT.get(content_type)
    if not ext:
        m = re.search(r"(\.[A-Za-z0-9]{2,5})$", file_name)
        candidate = m.group(1).lower() if m else ""
        if candidate in ALLOWED_EXT_SET:
            ext = candidate
        else:
            return jsonify({"error": "unsupported image format"}), 400
    try:
        raw = base64.b64decode(b64)
    except Exception:  # noqa: BLE001
        return jsonify({"error": "invalid base64"}), 400
    if len(raw) > 10 * 1024 * 1024:
        return jsonify({"error": "file too large"}), 413
    fname = "%d_%s%s" % (int(time.time() * 1000), uuid.uuid4().hex[:8], ext)
    with open(os.path.join(UPLOAD_DIR, fname), "wb") as f:
        f.write(raw)
    return jsonify({"url": "/uploads/" + fname})


init_db()
import_json_if_present()
seed_if_empty()

if __name__ == "__main__":
    from waitress import serve

    print("喜甜派对布置 · 管理工作台（NAS 独立版 %s）已启动: http://0.0.0.0:8088" % APP_VERSION)
    serve(app, host="0.0.0.0", port=8088, threads=8)
