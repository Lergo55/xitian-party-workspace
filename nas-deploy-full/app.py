# -*- coding: utf-8 -*-
"""喜甜派对🎉布置 · 管理工作台 — NAS 独立全功能版后端
Flask + SQLite，提供与 WorkBuddy 云端一致的数据接口，数据全部落本地。
"""
import base64
import json
import os
import re
import sqlite3
import time
import uuid

from flask import Flask, jsonify, request, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(BASE_DIR, "data"))
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
DB_PATH = os.path.join(DATA_DIR, "xitian.db")
IMPORT_FILE = os.path.join(DATA_DIR, "import.json")

app = Flask(__name__, static_folder="static", static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # base64 图片上限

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
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    conn = connect()
    conn.execute(
        "CREATE TABLE IF NOT EXISTS records ("
        "id TEXT PRIMARY KEY, db TEXT NOT NULL, data TEXT NOT NULL, created REAL NOT NULL)"
    )
    conn.execute("CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT)")
    conn.commit()
    conn.close()


def get_rev():
    conn = connect()
    row = conn.execute("SELECT value FROM kv WHERE key='rev'").fetchone()
    conn.close()
    return int(row["value"]) if row else 0


def bump_rev():
    rev = get_rev() + 1
    conn = connect()
    conn.execute(
        "INSERT INTO kv (key, value) VALUES ('rev', ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (str(rev),),
    )
    conn.commit()
    conn.close()


def new_id():
    return uuid.uuid4().hex[:22]


def opt_text(db, field, value):
    return OPTION_TEXT.get((db, field, value), value)


def resolve_value(db, name, prop_val):
    """把写入侧 PropertyValue（oneof）转成展示侧 FieldValue。"""
    ftype = FIELD_TYPES[db].get(name)
    if not ftype or not isinstance(prop_val, dict) or len(prop_val) != 1:
        return None
    (key, val), = prop_val.items()
    if val is None:
        return None
    if ftype == "select":
        return opt_text(db, name, str(val))
    if ftype == "multi_select":
        return [opt_text(db, name, str(x)) for x in (val if isinstance(val, list) else [val])]
    if ftype in ("currency", "number"):
        try:
            return float(val)
        except (TypeError, ValueError):
            return None
    if ftype == "checkbox":
        return bool(val)
    if ftype == "date":
        return str(val)[:10]
    if ftype == "image":
        if isinstance(val, dict):
            return val.get("images") or []
        return []
    return str(val)


def row_to_record(row):
    data = json.loads(row["data"])
    data["_id"] = row["id"]
    return data


# ---------------------------------------------------------------- seed & import
SAMPLE_ORDERS = [
    {"客户姓名": "【示例】王女士", "联系电话": "13800000001", "客户来源": "小红书", "布置内容": ["订婚宴"],
     "布置风格": "韩式简约", "布置日期": "2026-09-06", "订单状态": "已收定金", "报价": 5800,
     "是否已收定金": True, "定金金额": 1000, "定价金额": 5200, "是否需出城费": False, "备注": "逾期示例：布置日期已过但尚未完结"},
    {"客户姓名": "【示例】李先生", "联系电话": "13800000002", "客户来源": "抖音", "布置内容": ["生日派对", "气球花束"],
     "布置风格": "卡通多巴胺", "布置日期": "2026-09-12", "订单状态": "待沟通", "报价": 2600,
     "是否已收定金": False, "是否需出城费": False},
    {"客户姓名": "【示例】陈女士", "联系电话": "13800000003", "客户来源": "微信", "布置内容": ["宝宝周岁宴"],
     "布置风格": "森系ins风", "布置日期": "2026-09-20", "订单状态": "已收定金", "报价": 4200,
     "是否已收定金": True, "定金金额": 800, "定价金额": 3999, "是否需出城费": True, "出城费金额": 300, "出城车辆车牌": "粤A·12345"},
    {"客户姓名": "【示例】周先生", "联系电话": "13800000004", "客户来源": "朋友介绍", "布置内容": ["求婚布置"],
     "布置风格": "星空灯海", "布置日期": "2026-08-28", "订单状态": "已结算", "报价": 6999,
     "是否已收定金": True, "定金金额": 2000, "定价金额": 6666, "是否需出城费": False},
]
SAMPLE_EXPENSES = [
    {"支出项目": "【示例】气球与铝膜球采购", "支出类别": "物料采购", "金额": 480, "日期": "2026-09-05"},
    {"支出项目": "【示例】周岁宴花艺材料", "支出类别": "物料采购", "金额": 620, "日期": "2026-09-08"},
    {"支出项目": "【示例】出城交通油费", "支出类别": "交通运输", "金额": 200, "日期": "2026-08-28"},
]


def insert_record(db, data, rid=None):
    rid = rid or new_id()
    conn = connect()
    conn.execute(
        "INSERT OR REPLACE INTO records (id, db, data, created) VALUES (?,?,?,?)",
        (rid, db, json.dumps(data, ensure_ascii=False), time.time()),
    )
    conn.commit()
    conn.close()
    return rid


def seed_if_empty():
    conn = connect()
    n = conn.execute("SELECT COUNT(*) AS c FROM records").fetchone()["c"]
    conn.close()
    if n > 0:
        return
    for o in SAMPLE_ORDERS:
        insert_record("orders", o)
    for e in SAMPLE_EXPENSES:
        insert_record("expenses", e)
    bump_rev()
    print("[seed] 已写入示例数据")


def import_json_if_present():
    """data/import.json 存在时导入（在线版导出的备份格式），导入后改名防止重复。"""
    if not os.path.exists(IMPORT_FILE):
        return
    try:
        with open(IMPORT_FILE, encoding="utf-8") as f:
            payload = json.load(f)
        count = 0
        for db, key in (("orders", "orders"), ("expenses", "expenses")):
            for row in payload.get(key) or []:
                if not isinstance(row, dict):
                    continue
                rid = row.get("_id") or new_id()
                data = {k: v for k, v in row.items() if k != "_id"}
                insert_record(db, data, rid)
                count += 1
        bump_rev()
        os.rename(IMPORT_FILE, IMPORT_FILE + ".done")
        print("[import] 已导入 %d 条记录" % count)
    except Exception as exc:  # noqa: BLE001
        print("[import] 导入失败: %s" % exc)


# ---------------------------------------------------------------- routes
@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)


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
        page_size = min(int(request.args.get("pageSize") or 50), 200)
    except ValueError:
        page_size = 50
    start_cursor = request.args.get("startCursor")

    conn = connect()
    rows = conn.execute("SELECT * FROM records WHERE db=?", (db,)).fetchall()
    conn.close()
    records = [row_to_record(r) for r in rows]

    if sort_field:
        records.sort(
            key=lambda r: (r.get(sort_field) is None, r.get(sort_field) if r.get(sort_field) is not None else ""),
            reverse=(direction == "descending"),
        )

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
    row = conn.execute("SELECT * FROM records WHERE db=? AND id=?", (db, rid)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "not found"}), 404
    return jsonify({"result": row_to_record(row)})


@app.route("/api/records/<db>", methods=["POST"])
def api_add_record(db):
    if db not in SCHEMAS:
        return jsonify({"error": "unknown db"}), 404
    props = (request.get_json(force=True) or {}).get("properties") or {}
    data = {}
    for name, val in props.items():
        resolved = resolve_value(db, name, val)
        if resolved is not None:
            data[name] = resolved
    rid = insert_record(db, data)
    bump_rev()
    return jsonify({"id": rid})


@app.route("/api/records/<db>/<rid>", methods=["PATCH"])
def api_update_record(db, rid):
    if db not in SCHEMAS:
        return jsonify({"error": "unknown db"}), 404
    conn = connect()
    row = conn.execute("SELECT * FROM records WHERE db=? AND id=?", (db, rid)).fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "not found"}), 404
    data = json.loads(row["data"])
    props = (request.get_json(force=True) or {}).get("properties") or {}
    for name, val in props.items():
        resolved = resolve_value(db, name, val)
        if resolved is not None:
            data[name] = resolved
    conn.execute("UPDATE records SET data=? WHERE id=?", (json.dumps(data, ensure_ascii=False), rid))
    conn.commit()
    conn.close()
    bump_rev()
    return jsonify({"id": rid})


@app.route("/api/records/<db>/<rid>", methods=["DELETE"])
def api_delete_record(db, rid):
    if db not in SCHEMAS:
        return jsonify({"error": "unknown db"}), 404
    conn = connect()
    conn.execute("DELETE FROM records WHERE db=? AND id=?", (db, rid))
    conn.commit()
    conn.close()
    bump_rev()
    return jsonify({})


ALLOWED_EXT = {
    "image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "image/webp": ".webp",
    "image/bmp": ".bmp", "image/svg+xml": ".svg", "image/heic": ".heic",
    "image/heif": ".heif", "image/tiff": ".tiff",
}


@app.route("/api/upload", methods=["POST"])
def api_upload():
    body = request.get_json(force=True) or {}
    b64 = body.get("data") or ""
    content_type = body.get("contentType") or ""
    file_name = body.get("fileName") or "image"
    if not b64:
        return jsonify({"error": "empty data"}), 400
    ext = ALLOWED_EXT.get(content_type)
    if not ext:
        m = re.search(r"\.([A-Za-z0-9]{2,5})$", file_name)
        ext = "." + m.group(1).lower() if m else ".jpg"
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
seed_if_empty()
import_json_if_present()

if __name__ == "__main__":
    from waitress import serve

    print("喜甜派对·管理工作台（NAS 独立版）已启动: http://0.0.0.0:8088")
    serve(app, host="0.0.0.0", port=8088, threads=8)
