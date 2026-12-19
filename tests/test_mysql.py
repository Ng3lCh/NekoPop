"""Pruebas de integración con MySQL REAL. Usar base exclusiva *_test, nunca producción."""
import os
from datetime import datetime
import pytest
from app import create_app, digest
import db

pytestmark=pytest.mark.skipif(not os.getenv("NEKOPOP_TEST_DB"),reason="Configura NEKOPOP_TEST_DB (base dedicada terminada en _test).")
PASSWORD="Demo-test-1234!"
TABLES=("sesiones","intentos_login","productos","proveedores","categorias","usuarios")

@pytest.fixture(scope="module")
def app():
    name=os.environ["NEKOPOP_TEST_DB"]
    if not name.endswith("_test"):
        pytest.fail("La base de pruebas debe terminar en _test.")
    application=create_app({"TESTING":True,"SECRET_KEY":"integration-test-key-1234567890",
        "DB_NAME":name,"SESSION_COOKIE_SECURE":False,"SESSION_IDLE_SECONDS":60})
    with application.app_context():
        # Requiere BD dedicada vacía. Si contiene las tablas del proyecto, detener para evitar borrar datos.
        current=db.query("SHOW TABLES")
        if current:
            pytest.fail("La base de pruebas no está vacía. Crea otra BD exclusiva.")
        db.import_sql("schema.sql")
        db.import_sql("demo.sql")
    os.environ["ADMIN_PASSWORD"]=PASSWORD
    os.environ["ADMIN_USERNAME"]="admin"
    result=application.test_cli_runner().invoke(args=["init-db"])
    assert result.exit_code==0,result.output
    yield application
    with application.app_context():
        for table in TABLES:
            db.execute(f"DROP TABLE IF EXISTS {table}")
        db.commit()

def csrf(c):
    with c.session_transaction() as s:
        return s["csrf"]

def login(c, username="admin", password=PASSWORD):
    c.get("/login")
    return c.post("/login",data=dict(usuario=username,password=password,csrf_token=csrf(c)),follow_redirects=False)

def post(c,path,fields=None):
    return c.post(path,data={**(fields or {}),"csrf_token":csrf(c)},follow_redirects=False)

def row(app,sql,params=()):
    with app.app_context():
        return db.query(sql,params,one=True)

@pytest.fixture
def client(app):
    c=app.test_client()
    assert login(c).status_code==302
    return c

def test_login_and_unique_token(app):
    c=app.test_client()
    assert login(c,password="incorrecta").status_code==401
    assert login(c).status_code==302
    with c.session_transaction() as s:
        raw=s["token"]
    entry=row(app,"SELECT * FROM sesiones WHERE token_hash=%s",(digest(raw),))
    assert entry and entry["token_hash"]!=raw and entry["revocada_en"] is None
    c2=app.test_client()
    assert login(c2).status_code==302
    with c2.session_transaction() as s:
        assert s["token"]!=raw
    assert c.get("/").status_code==200

def test_renewal_state_and_expiration(app,client):
    with client.session_transaction() as s:
        token=digest(s["token"])
    with app.app_context():
        db.execute("UPDATE sesiones SET expira_en=DATE_ADD(UTC_TIMESTAMP(6),INTERVAL 10 SECOND) WHERE token_hash=%s",(token,))
        db.commit()
    before=row(app,"SELECT expira_en FROM sesiones WHERE token_hash=%s",(token,))["expira_en"]
    status=client.get("/sesion/estado")
    assert status.status_code==200 and status.json["remaining"]<=10
    assert row(app,"SELECT expira_en FROM sesiones WHERE token_hash=%s",(token,))["expira_en"]==before
    assert client.get("/catalogos/productos").status_code==200
    assert row(app,"SELECT expira_en FROM sesiones WHERE token_hash=%s",(token,))["expira_en"]>before
    with app.app_context():
        db.execute("UPDATE sesiones SET expira_en=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 SECOND) WHERE token_hash=%s",(token,))
        db.commit()
    assert client.get("/sesion/estado").status_code==401
    assert client.get("/catalogos/productos").status_code==302
    assert row(app,"SELECT revocada_en FROM sesiones WHERE token_hash=%s",(token,))["revocada_en"] is not None

@pytest.mark.parametrize("key,fields,unique,edit",[ 
 ("categorias",{"nombre":"Prueba Cat","descripcion":"Uno"},"nombre",{"descripcion":"Dos"}),
 ("proveedores",{"nombre":"Prueba Prov","contacto":"Nora","correo":"nora@example.com","telefono":"555"},"nombre",{"contacto":"Mika"}),
 ("productos",{"sku":"TEST-100","nombre":"Figura test","serie":"Original","precio":"49.90","stock":"3"},"sku",{"precio":"59.90","stock":"4"}),
 ("usuarios",{"nombre":"Usuario prueba","usuario":"tester100","correo":"tester100@example.com","rol":"operador","password":"demo-test-123!"},"usuario",{"nombre":"Usuario editado","password":""}),
])
def test_crud(app,client,key,fields,unique,edit):
    fields=dict(fields)
    if key=="productos":
        fields["categoria_id"]=str(row(app,"SELECT id FROM categorias WHERE nombre='Figuras'")["id"])
        fields["proveedor_id"]=str(row(app,"SELECT id FROM proveedores WHERE nombre='Sakura Distribución'")["id"])
    assert client.get(f"/catalogos/{key}").status_code==200
    assert client.get(f"/catalogos/{key}/nuevo").status_code==200
    r=post(client,f"/catalogos/{key}/nuevo",fields)
    assert r.status_code==302,r.get_data(as_text=True)
    record=row(app,f"SELECT * FROM {key} WHERE {unique}=%s",(fields[unique],))
    assert record["lActivo"]==1
    item=record["id"]
    assert client.get(f"/catalogos/{key}/{item}/editar").status_code==200
    assert post(client,f"/catalogos/{key}/{item}/editar",{**fields,**edit}).status_code==302
    updated=row(app,f"SELECT * FROM {key} WHERE id=%s",(item,))
    for col,val in edit.items():
        if col not in ("password","precio","stock"):
            assert updated[col]==val
    if key=="productos":
        assert str(updated["precio"])=="59.90" and updated["stock"]==4
    if key=="usuarios":
        assert updated["password_hash"]==record["password_hash"]
    assert post(client,f"/catalogos/{key}/{item}/estado").status_code==302
    assert row(app,f"SELECT lActivo FROM {key} WHERE id=%s",(item,))["lActivo"]==0
    found=client.get(f"/catalogos/{key}?estado=inactivos&q={fields[unique]}")
    assert found.status_code==200 and fields[unique].encode() in found.data
    assert post(client,f"/catalogos/{key}/{item}/estado").status_code==302
    assert row(app,f"SELECT lActivo FROM {key} WHERE id=%s",(item,))["lActivo"]==1

def test_permission_logout_and_relations(app,client):
    # El catálogo de usuarios exige administrador.
    assert post(client,"/catalogos/usuarios/nuevo",{"nombre":"Operador permisos","usuario":"permtester","correo":"permtester@example.com","rol":"operador","password":"demo-test-123!"}).status_code==302
    op=app.test_client()
    assert login(op,"permtester","demo-test-123!").status_code==302
    assert op.get("/catalogos/usuarios").status_code==403
    operator_id=row(app,"SELECT id FROM usuarios WHERE usuario='permtester'")["id"]
    assert post(client,f"/catalogos/usuarios/{operator_id}/estado").status_code==302
    assert op.get("/sesion/estado").status_code==401
    category_id=row(app,"SELECT id FROM categorias WHERE nombre='Figuras'")["id"]
    assert post(client,f"/catalogos/categorias/{category_id}/estado").status_code==302
    assert row(app,"SELECT lActivo FROM categorias WHERE id=%s",(category_id,))["lActivo"]==1
    admin_id=row(app,"SELECT id FROM usuarios WHERE usuario='admin'")["id"]
    assert post(client,f"/catalogos/usuarios/{admin_id}/estado").status_code==302
    assert row(app,"SELECT lActivo FROM usuarios WHERE id=%s",(admin_id,))["lActivo"]==1
    assert post(client,"/logout").status_code==302
    assert client.get("/").status_code==302
