"""Definiciones de los cuatro catálogos; no se aceptan identificadores SQL externos."""
from decimal import Decimal, InvalidOperation
import re

def field(name, label, length=100, kind="text", required=True, **kw):
    return dict(name=name, label=label, length=length, kind=kind, required=required, **kw)

CATALOGS = {
 "productos": dict(title="Productos", singular="producto", icon="package", color="pink", description="Colecciones, mercancía y existencias.",
    columns=[("sku","SKU"),("nombre","Producto"),("serie","Anime / serie"),("categoria","Categoría"),("proveedor","Proveedor"),("precio","Precio"),("stock","Stock")],
    fields=[field("sku","SKU",35),field("nombre","Nombre del producto",120),field("serie","Anime / serie",100,required=False),
            field("categoria_id","Categoría",kind="relation",table="categorias"),field("proveedor_id","Proveedor",kind="relation",table="proveedores"),
            field("precio","Precio (MXN)",kind="decimal"),field("stock","Stock",kind="integer")],
    search=["t.sku","t.nombre","t.serie","c.nombre","p.nombre"],
    select="t.*, c.nombre AS categoria, p.nombre AS proveedor",
    join="JOIN categorias c ON t.categoria_id=c.id JOIN proveedores p ON t.proveedor_id=p.id"),
 "categorias": dict(title="Categorías", singular="categoría", icon="grid", color="violet", description="Organiza el inventario por tipo de artículo.",
    columns=[("nombre","Categoría"),("descripcion","Descripción")], fields=[field("nombre","Nombre",80),field("descripcion","Descripción",255,required=False)],
    search=["t.nombre","t.descripcion"],select="t.*",join=""),
 "proveedores": dict(title="Proveedores", singular="proveedor", icon="truck", color="mint", description="Administra tus contactos de distribución.",
    columns=[("nombre","Proveedor"),("contacto","Contacto"),("correo","Correo"),("telefono","Teléfono")],
    fields=[field("nombre","Nombre de la empresa",100),field("contacto","Persona de contacto",100,required=False),field("correo","Correo",150,kind="email",required=False),field("telefono","Teléfono",30,required=False)],
    search=["t.nombre","t.contacto","t.correo","t.telefono"],select="t.*",join=""),
 "usuarios": dict(title="Usuarios", singular="usuario", icon="users", color="blue", description="Cuentas y permisos de acceso al panel.",
    columns=[("nombre","Nombre"),("usuario","Usuario"),("correo","Correo"),("rol","Rol")],
    fields=[field("nombre","Nombre completo",100),field("usuario","Usuario",50),field("correo","Correo",150,kind="email"),
            field("rol","Rol",kind="choice",choices=[("admin","Administrador"),("operador","Operador")]),field("password","Contraseña",128,kind="password")],
    search=["t.nombre","t.usuario","t.correo","t.rol"],select="t.id,t.nombre,t.usuario,t.correo,t.rol,t.lActivo,t.creado_en",join="")
}

def validate_form(key, source, editing=False):
    values, errors = {}, {}
    for f in CATALOGS[key]["fields"]:
        name,kind=f["name"],f["kind"]
        raw=source.get(name,"")
        val=raw if kind=="password" else raw.strip()
        if editing and kind=="password" and not val:
            continue
        if not val:
            if f["required"]:
                errors[name]="Este campo es obligatorio."
            else:
                values[name]=""
            continue
        try:
            if kind=="integer":
                if not re.fullmatch(r"[0-9]{1,8}",val):
                    raise ValueError("Ingresa una cantidad entera de 0 a 99,999,999.")
                values[name]=int(val)
            elif kind=="decimal":
                if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?",val):
                    raise ValueError("Ingresa un precio válido con hasta dos decimales.")
                values[name]=Decimal(val)
            elif kind=="relation":
                if not re.fullmatch(r"[0-9]{1,10}",val) or not 1<=int(val)<=4294967295:
                    raise ValueError("Selecciona una opción válida.")
                values[name]=int(val)
            elif kind=="choice":
                if val not in dict(f["choices"]):
                    raise ValueError("Selecciona una opción válida.")
                values[name]=val
            else:
                if len(val)>f["length"]:
                    raise ValueError(f"Máximo {f['length']} caracteres.")
                if kind=="email" and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",val):
                    raise ValueError("Ingresa un correo válido.")
                if kind=="password" and len(val)<10:
                    raise ValueError("Usa una contraseña de al menos 10 caracteres.")
                if name=="usuario" and not re.fullmatch(r"[A-Za-z0-9_.-]{3,50}",val):
                    raise ValueError("Usa 3–50 letras, números, puntos, guiones o guiones bajos.")
                values[name]=val
        except (ValueError, InvalidOperation) as exc:
            errors[name]=str(exc)
    return values,errors
