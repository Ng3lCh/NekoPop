"""Conexión MySQL por petición y transacciones."""
import os
import ssl
from pathlib import Path
import pymysql
from flask import current_app, g

ROOT=Path(__file__).resolve().parent

def get_db():
    if "db" not in g:
        cfg=current_app.config
        context=None
        if cfg["DB_SSL"]:
            context=ssl.create_default_context(cafile=cfg["DB_SSL_CA"] or None, cadata=cfg["DB_SSL_CA_PEM"] or None)
        g.db=pymysql.connect(host=cfg["DB_HOST"],port=cfg["DB_PORT"],user=cfg["DB_USER"],password=cfg["DB_PASSWORD"],
            database=cfg["DB_NAME"],charset="utf8mb4",cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,connect_timeout=10,read_timeout=15,write_timeout=15,ssl=context)
        with g.db.cursor() as cursor:
            cursor.execute("SET time_zone = '+00:00'")
    return g.db

def query(sql, params=(), one=False):
    with get_db().cursor() as cur:
        cur.execute(sql,params)
        return cur.fetchone() if one else cur.fetchall()

def execute(sql, params=()):
    with get_db().cursor() as cur:
        cur.execute(sql,params)
        return cur.lastrowid,cur.rowcount

def commit():
    get_db().commit()

def rollback():
    get_db().rollback()

def close_db(_error=None):
    conn=g.pop("db",None)
    if conn is not None:
        conn.close()

def import_sql(name):
    # Archivos controlados por el proyecto; no contienen procedimientos ni ; dentro de cadenas.
    text=(ROOT/"sql"/name).read_text(encoding="utf-8")
    text="\n".join(line for line in text.splitlines() if not line.strip().startswith("--"))
    for statement in text.split(";"):
        if statement.strip():
            execute(statement.strip())
    commit()
