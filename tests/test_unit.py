from decimal import Decimal
import pytest
from app import create_app, digest
from catalogs import CATALOGS, validate_form

def test_four_catalogs():
    assert set(CATALOGS)=={"usuarios","productos","categorias","proveedores"}

def test_validation():
    fields={"sku":"P-1","nombre":"Figura","serie":"Serie","categoria_id":"1","proveedor_id":"2","precio":"129.90","stock":"0"}
    data,errors=validate_form("productos",fields)
    assert not errors and data["precio"]==Decimal("129.90") and data["stock"]==0
    fields.update(precio="-1",stock="1.5",categoria_id="abc")
    _,errors=validate_form("productos",fields)
    assert set(errors)=={"precio","stock","categoria_id"}

def test_password_and_email_validation():
    data={"nombre":"Ana","usuario":"a","correo":"invalid","rol":"root","password":"123"}
    _,errors=validate_form("usuarios",data)
    assert set(errors)=={"usuario","correo","rol","password"}
    data.update(usuario="ana",correo="ana@example.com",rol="admin",password="")
    values,errors=validate_form("usuarios",data,editing=True)
    assert not errors and "password" not in values

def test_hash_token():
    assert len(digest("token"))==64 and digest("token")!=digest("token2") and digest("token")!="token"

def test_public_pages_and_csrf():
    app=create_app({"TESTING":True,"SECRET_KEY":"test-key","SESSION_COOKIE_SECURE":False})
    with app.test_client() as c:
        r=c.get("/login")
        assert r.status_code==200 and b"csrf_token" in r.data
        assert r.headers["Cache-Control"]=="no-store"
        assert c.get("/health").get_json()=={"status":"ok"}
        assert c.post("/login",data={"usuario":"admin","password":"test"}).status_code==400
        assert c.get("/").status_code==302
        assert c.get("/sesion/estado").status_code==401
        assert c.get("/no-existe").status_code==404
