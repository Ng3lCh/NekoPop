"""NekoPop: Flask + MySQL. Ejecutar desde la raíz del proyecto."""
import hashlib
import hmac
import math
import os
import secrets
from functools import wraps

import click
import pymysql
from dotenv import load_dotenv
from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db
from catalogs import CATALOGS, validate_form

load_dotenv()
DUMMY_HASH=generate_password_hash("unused-"+secrets.token_hex(20))

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def env_bool(name, default=False):
    return os.getenv(name, str(default)).lower() in ("true","1","yes")

def create_app(config=None):
    app=Flask(__name__)
    on_render=env_bool("RENDER")
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY") or (None if on_render else secrets.token_hex(32)),
        DB_HOST=os.getenv("DB_HOST","127.0.0.1"),
        DB_PORT=int(os.getenv("DB_PORT","3306")), DB_NAME=os.getenv("DB_NAME","nekopop"),
        DB_USER=os.getenv("DB_USER","nekopop_app"), DB_PASSWORD=os.getenv("DB_PASSWORD",""),
        DB_SSL=env_bool("DB_SSL",on_render), DB_SSL_CA=os.getenv("DB_SSL_CA",""),
        DB_SSL_CA_PEM=os.getenv("DB_SSL_CA_PEM",""),
        SESSION_IDLE_SECONDS=int(os.getenv("SESSION_IDLE_SECONDS","60")),
        SESSION_COOKIE_NAME="nekopop_session", SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=env_bool("COOKIE_SECURE",on_render),
        MAX_CONTENT_LENGTH=64*1024
    )
    if config:
        app.config.update(config)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("Configura SECRET_KEY con una clave aleatoria persistente.")
    if not 5<=app.config["SESSION_IDLE_SECONDS"]<=86400:
        raise RuntimeError("SESSION_IDLE_SECONDS debe estar entre 5 y 86400.")
    if on_render and (not app.config["DB_SSL"] or not app.config["SESSION_COOKIE_SECURE"]):
        raise RuntimeError("En Render activa DB_SSL y COOKIE_SECURE.")
    app.teardown_appcontext(db.close_db)

    def csrf_token():
        if "csrf" not in session:
            session["csrf"]=secrets.token_urlsafe(32)
        return session["csrf"]

    @app.context_processor
    def common():
        return {"catalogs":CATALOGS,"csrf_token":csrf_token,"user":g.get("user"),"remaining":g.get("remaining",0),
                "timeout":app.config["SESSION_IDLE_SECONDS"]}

    def authorize(key):
        if key not in CATALOGS:
            abort(404)
        if key=="usuarios" and g.user["rol"]!="admin":
            abort(403)
        return CATALOGS[key]

    def revoke(token):
        if token:
            db.execute("UPDATE sesiones SET revocada_en=UTC_TIMESTAMP(6) WHERE token_hash=%s AND revocada_en IS NULL",(digest(token),))
            db.commit()

    def load_session(renew):
        token=session.get("token")
        uid=session.get("uid")
        if not token or not uid:
            return False
        token_hash=digest(token)
        seconds=app.config["SESSION_IDLE_SECONDS"]
        if renew:
            _,n=db.execute("""UPDATE sesiones s JOIN usuarios u ON u.id=s.usuario_id
                SET s.ultima_actividad=UTC_TIMESTAMP(6), s.expira_en=DATE_ADD(UTC_TIMESTAMP(6), INTERVAL %s SECOND)
                WHERE s.token_hash=%s AND s.usuario_id=%s AND s.revocada_en IS NULL
                  AND s.expira_en>UTC_TIMESTAMP(6) AND u.lActivo=1""",(seconds,token_hash,uid))
        row=db.query("""SELECT u.id,u.nombre,u.usuario,u.rol,
                       TIMESTAMPDIFF(MICROSECOND,UTC_TIMESTAMP(6),s.expira_en)/1000000 AS remaining
                       FROM sesiones s JOIN usuarios u ON u.id=s.usuario_id
                       WHERE s.token_hash=%s AND s.usuario_id=%s AND s.revocada_en IS NULL
                         AND s.expira_en>UTC_TIMESTAMP(6) AND u.lActivo=1""",(token_hash,uid),one=True)
        if not row:
            db.execute("UPDATE sesiones SET revocada_en=UTC_TIMESTAMP(6) WHERE token_hash=%s AND revocada_en IS NULL",(token_hash,))
            db.commit()
            session.clear()
            return False
        db.commit()
        g.remaining=max(0,math.ceil(float(row.pop("remaining"))))
        g.user=row
        return True

    @app.before_request
    def protect():
        g.user=None
        ep=request.endpoint
        if ep in (None,"static","health"):
            return None
        if request.method=="POST":
            expected=session.get("csrf","")
            received=request.form.get("csrf_token","")
            if not expected or not hmac.compare_digest(expected,received):
                abort(400,description="La solicitud no tiene un token de seguridad válido. Actualiza la página.")
        if ep=="session_status":
            return None
        if ep=="login":
            if request.method=="GET" and session.get("token") and load_session(False):
                return redirect(url_for("dashboard"))
            return None
        if not load_session(renew=ep!="logout"):
            flash("Tu sesión terminó o aún no has iniciado sesión.","warning")
            return redirect(url_for("login"))

    @app.after_request
    def headers(response):
        if request.endpoint!="static":
            response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Frame-Options"]="DENY"
        response.headers["Referrer-Policy"]="same-origin"
        response.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        return response

    @app.get("/health")
    def health():
        # Estado del proceso; no expone información de la BD ni renueva sesiones.
        return jsonify(status="ok")

    @app.route("/login", methods=["GET","POST"])
    def login():
        if request.method=="POST":
            username=request.form.get("usuario","").strip()[:50]
            password=request.form.get("password","")
            # Ventana de 5 minutos, por nombre de usuario (sin almacenar el nombre).
            identifier=digest(username.casefold())
            db.execute("""INSERT INTO intentos_login(identificador,cantidad,ventana_inicio)
                VALUES (%s,0,UTC_TIMESTAMP(6)) ON DUPLICATE KEY UPDATE identificador=identificador""",(identifier,))
            attempt=db.query("SELECT cantidad,ventana_inicio > DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 5 MINUTE) AS reciente FROM intentos_login WHERE identificador=%s FOR UPDATE",(identifier,),one=True)
            if not attempt["reciente"]:
                db.execute("UPDATE intentos_login SET cantidad=0,ventana_inicio=UTC_TIMESTAMP(6) WHERE identificador=%s",(identifier,))
            elif attempt["cantidad"]>=8:
                db.commit()
                flash("Demasiados intentos. Espera cinco minutos antes de volver a probar.","warning")
                return render_template("login.html"),429
            row=db.query("SELECT id,password_hash,lActivo FROM usuarios WHERE usuario=%s",(username,),one=True)
            valid=check_password_hash(row["password_hash"] if row else DUMMY_HASH,password) if len(password)<=128 else False
            if not row or not row["lActivo"] or not valid:
                db.execute("UPDATE intentos_login SET cantidad=cantidad+1 WHERE identificador=%s",(identifier,))
                db.commit()
                flash("Usuario o contraseña incorrectos.","danger")
                return render_template("login.html"),401
            db.execute("DELETE FROM intentos_login WHERE identificador=%s",(identifier,))
            # Si se inicia otra sesión en el mismo navegador, revocar su token anterior.
            old=session.get("token")
            if old:
                db.execute("UPDATE sesiones SET revocada_en=UTC_TIMESTAMP(6) WHERE token_hash=%s AND revocada_en IS NULL",(digest(old),))
            token=secrets.token_urlsafe(32)
            db.execute("""INSERT INTO sesiones(usuario_id,token_hash,creada_en,ultima_actividad,expira_en)
                VALUES (%s,%s,UTC_TIMESTAMP(6),UTC_TIMESTAMP(6),DATE_ADD(UTC_TIMESTAMP(6),INTERVAL %s SECOND))""",
                (row["id"],digest(token),app.config["SESSION_IDLE_SECONDS"]))
            db.commit()
            session.clear()
            session["uid"]=row["id"]
            session["token"]=token
            csrf_token()
            flash("¡Bienvenido a NekoPop!","success")
            return redirect(url_for("dashboard"))
        if request.args.get("expired")=="1":
            flash("Tu sesión expiró por inactividad. Inicia sesión nuevamente.","warning")
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        revoke(session.get("token"))
        session.clear()
        flash("Sesión cerrada correctamente.","success")
        return redirect(url_for("login"))

    @app.get("/sesion/estado")
    def session_status():
        # Consulta de solo validación: nunca extiende el tiempo. Útil con varias pestañas.
        if not load_session(False):
            return jsonify(active=False),401
        return jsonify(active=True,remaining=g.remaining)

    @app.get("/")
    def dashboard():
        counts={k:db.query(f"SELECT COUNT(*) AS n FROM {k} WHERE lActivo=1",one=True)["n"]
                for k in CATALOGS if k!="usuarios" or g.user["rol"]=="admin"}
        stats=db.query("SELECT COALESCE(SUM(stock),0) AS units,COALESCE(SUM(stock*precio),0) AS value,COALESCE(SUM(stock<=5),0) AS low FROM productos WHERE lActivo=1",one=True)
        latest=db.query("""SELECT t.id,t.sku,t.nombre,t.stock,t.precio,c.nombre AS categoria
          FROM productos t JOIN categorias c ON c.id=t.categoria_id WHERE t.lActivo=1 ORDER BY t.id DESC LIMIT 5""")
        groups=db.query("""SELECT c.nombre, COUNT(t.id) AS n FROM categorias c
          LEFT JOIN productos t ON t.categoria_id=c.id AND t.lActivo=1 WHERE c.lActivo=1
          GROUP BY c.id,c.nombre ORDER BY n DESC,c.nombre LIMIT 8""")
        return render_template("dashboard.html",counts=counts,stats=stats,latest=latest,groups=groups)

    @app.get("/catalogos/<key>")
    def listing(key):
        cfg=authorize(key)
        q=request.args.get("q","").strip()[:120]
        status=request.args.get("estado","activos")
        if status not in ("activos","inactivos","todos"):
            status="activos"
        page=max(1,min(request.args.get("pagina",1,type=int),100000))
        filters,params=[],[]
        if status!="todos":
            filters.append("t.lActivo=%s")
            params.append(int(status=="activos"))
        if q:
            filters.append("("+" OR ".join(col+" LIKE %s" for col in cfg["search"])+")")
            params.extend(["%"+q+"%"]*len(cfg["search"]))
        where=" WHERE "+" AND ".join(filters) if filters else ""
        source=f" FROM {key} t {cfg['join']}"+where
        total=db.query("SELECT COUNT(*) AS n"+source,tuple(params),one=True)["n"]
        pages=max(1,math.ceil(total/12))
        page=min(page,pages)
        rows=db.query("SELECT "+cfg["select"]+source+" ORDER BY t.id DESC LIMIT %s OFFSET %s",tuple(params+[12,(page-1)*12]))
        nums=db.query(f"SELECT COUNT(*) AS total,COALESCE(SUM(lActivo=1),0) AS activos FROM {key}",one=True)
        return render_template("catalog.html",key=key,cfg=cfg,rows=rows,q=q,status=status,total=total,page=page,pages=pages,nums=nums)

    @app.route("/catalogos/<key>/nuevo",methods=["GET","POST"])
    @app.route("/catalogos/<key>/<int:item_id>/editar",methods=["GET","POST"])
    def editor(key,item_id=None):
        cfg=authorize(key)
        editing=item_id is not None
        record=db.query(f"SELECT * FROM {key} WHERE id=%s",(item_id,),one=True) if editing else {}
        if editing and not record:
            abort(404)
        if editing and not record["lActivo"]:
            flash("Reactiva el registro antes de editarlo.","warning")
            return redirect(url_for("listing",key=key,estado="inactivos"))
        options={}
        for f in cfg["fields"]:
            if f["kind"]=="relation":
                options[f["name"]]=db.query(f"SELECT id,nombre FROM {f['table']} WHERE lActivo=1 ORDER BY nombre")
        errors={}
        submitted=dict(record)
        submitted.pop("password_hash",None)
        if request.method=="POST":
            submitted={f["name"]:request.form.get(f["name"],"") for f in cfg["fields"] if f["kind"]!="password"}
            values,errors=validate_form(key,request.form,editing)
            for f in cfg["fields"]:
                name=f["name"]
                if f["kind"]=="relation" and name in values and not db.query(f"SELECT id FROM {f['table']} WHERE id=%s AND lActivo=1 FOR UPDATE",(values[name],),one=True):
                    errors[name]="Selecciona un registro activo."
            if key=="usuarios" and editing and item_id==g.user["id"] and values.get("rol")!="admin":
                errors["rol"]="No puedes quitarte tu propio permiso de administrador."
            if not errors:
                if key=="usuarios" and "password" in values:
                    values["password_hash"]=generate_password_hash(values.pop("password"))
                try:
                    if editing:
                        assignments=",".join(c+"=%s" for c in values)
                        db.execute(f"UPDATE {key} SET {assignments} WHERE id=%s",(*values.values(),item_id))
                        if key=="usuarios" and ("password_hash" in values or values.get("rol")!=record["rol"]):
                            db.execute("UPDATE sesiones SET revocada_en=UTC_TIMESTAMP(6) WHERE usuario_id=%s AND revocada_en IS NULL",(item_id,))
                    else:
                        cols=",".join(values)
                        holders=",".join(["%s"]*len(values))
                        db.execute(f"INSERT INTO {key} ({cols}) VALUES ({holders})",tuple(values.values()))
                    db.commit()
                    flash("Registro actualizado correctamente." if editing else "Registro creado correctamente.","success")
                    return redirect(url_for("listing",key=key))
                except pymysql.err.IntegrityError as exc:
                    db.rollback()
                    errors["general"]="El registro tiene un valor duplicado (nombre, usuario, correo o SKU)." if exc.args[0]==1062 else "No fue posible guardar: revisa los datos relacionados."
            else:
                db.rollback()
        return render_template("form.html",key=key,cfg=cfg,values=submitted,errors=errors,options=options,editing=editing), (400 if errors else 200)

    @app.post("/catalogos/<key>/<int:item_id>/estado")
    def toggle(key,item_id):
        authorize(key)
        record=db.query(f"SELECT * FROM {key} WHERE id=%s FOR UPDATE",(item_id,),one=True)
        if not record:
            db.rollback()
            abort(404)
        old=bool(record["lActivo"])
        if key=="usuarios" and old and item_id==g.user["id"]:
            db.rollback()
            flash("No puedes desactivar tu propia cuenta.","warning")
            return redirect(url_for("listing",key=key))
        if old and key in ("categorias","proveedores"):
            col="categoria_id" if key=="categorias" else "proveedor_id"
            if db.query(f"SELECT id FROM productos WHERE {col}=%s AND lActivo=1 LIMIT 1 FOR UPDATE",(item_id,),one=True):
                db.rollback()
                flash("Hay productos activos asociados. Desactívalos o reasígnalos primero.","warning")
                return redirect(url_for("listing",key=key))
        if not old and key=="productos":
            for table,col in (("categorias","categoria_id"),("proveedores","proveedor_id")):
                if not db.query(f"SELECT id FROM {table} WHERE id=%s AND lActivo=1 FOR UPDATE",(record[col],),one=True):
                    db.rollback()
                    flash("Reactiva primero la categoría y el proveedor asociados.","warning")
                    return redirect(url_for("listing",key=key,estado="inactivos"))
        db.execute(f"UPDATE {key} SET lActivo=%s WHERE id=%s",(int(not old),item_id))
        if key=="usuarios" and old:
            db.execute("UPDATE sesiones SET revocada_en=UTC_TIMESTAMP(6) WHERE usuario_id=%s AND revocada_en IS NULL",(item_id,))
        db.commit()
        flash("Registro desactivado. Se conserva en la base de datos." if old else "Registro reactivado.","success")
        return redirect(url_for("listing",key=key,estado="activos" if old else "inactivos"))

    @app.cli.command("init-db")
    @click.option("--demo",is_flag=True,help="Carga el inventario ficticio.")
    def init_db(demo):
        db.import_sql("schema.sql")
        if demo:
            db.import_sql("demo.sql")
        password=os.getenv("ADMIN_PASSWORD","")
        username=os.getenv("ADMIN_USERNAME","admin")
        current=db.query("SELECT id FROM usuarios WHERE rol='admin' AND lActivo=1 LIMIT 1",one=True)
        if not current:
            if not password:
                raise click.ClickException("Tablas creadas. Define ADMIN_PASSWORD (mínimo 10 caracteres) y ejecuta de nuevo.")
            values,errors=validate_form("usuarios",{"nombre":"Administrador NekoPop","usuario":username,"correo":"admin@nekopop.example","rol":"admin","password":password})
            if errors:
                raise click.ClickException("Datos iniciales inválidos: "+", ".join(errors))
            db.execute("INSERT INTO usuarios(nombre,usuario,correo,rol,password_hash) VALUES (%s,%s,%s,%s,%s)",
                       (values["nombre"],values["usuario"],values["correo"],values["rol"],generate_password_hash(password)))
            db.commit()
            click.echo("Administrador creado.")
        click.echo("Base de datos inicializada.")

    @app.errorhandler(pymysql.MySQLError)
    def database_error(error):
        app.logger.exception("Error de base de datos")
        try:
            db.rollback()
        except Exception:
            pass
        return render_template("error.html",code=503,message="No se pudo completar la operación con MySQL. Inténtalo de nuevo."),503

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(413)
    def error_page(error):
        messages={400:"Solicitud no válida. Actualiza la página y vuelve a intentarlo.",403:"No tienes permiso para abrir esta sección.",404:"No encontramos esa página o registro.",405:"Esta operación no está permitida.",413:"El formulario es demasiado grande."}
        return render_template("error.html",code=error.code,message=messages.get(error.code,"Ocurrió un error.")),error.code

    return app

app=create_app()

if __name__=="__main__":
    app.run()
