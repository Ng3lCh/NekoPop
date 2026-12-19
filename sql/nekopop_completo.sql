
SET NAMES utf8mb4;
CREATE TABLE IF NOT EXISTS usuarios (
 id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 nombre VARCHAR(100) NOT NULL,
 usuario VARCHAR(50) NOT NULL UNIQUE,
 correo VARCHAR(150) NOT NULL UNIQUE,
 password_hash VARCHAR(255) NOT NULL,
 rol ENUM('admin','operador') NOT NULL DEFAULT 'operador',
 lActivo TINYINT(1) NOT NULL DEFAULT 1,
 creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS categorias (
 id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 nombre VARCHAR(80) NOT NULL UNIQUE,
 descripcion VARCHAR(255) NOT NULL DEFAULT '',
 lActivo TINYINT(1) NOT NULL DEFAULT 1,
 creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS proveedores (
 id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 nombre VARCHAR(100) NOT NULL UNIQUE,
 contacto VARCHAR(100) NOT NULL DEFAULT '',
 correo VARCHAR(150) NOT NULL DEFAULT '',
 telefono VARCHAR(30) NOT NULL DEFAULT '',
 lActivo TINYINT(1) NOT NULL DEFAULT 1,
 creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS productos (
 id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 sku VARCHAR(35) NOT NULL UNIQUE,
 nombre VARCHAR(120) NOT NULL,
 serie VARCHAR(100) NOT NULL DEFAULT '',
 categoria_id INT UNSIGNED NOT NULL,
 proveedor_id INT UNSIGNED NOT NULL,
 precio DECIMAL(10,2) NOT NULL CHECK (precio >= 0),
 stock INT UNSIGNED NOT NULL DEFAULT 0,
 lActivo TINYINT(1) NOT NULL DEFAULT 1,
 creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT fk_producto_categoria FOREIGN KEY (categoria_id) REFERENCES categorias(id),
 CONSTRAINT fk_producto_proveedor FOREIGN KEY (proveedor_id) REFERENCES proveedores(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE IF NOT EXISTS sesiones (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 usuario_id INT UNSIGNED NOT NULL,
 token_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
 creada_en DATETIME(6) NOT NULL,
 ultima_actividad DATETIME(6) NOT NULL,
 expira_en DATETIME(6) NOT NULL,
 revocada_en DATETIME(6) NULL,
 INDEX ix_sesion_usuario (usuario_id),
 INDEX ix_sesion_expira (expira_en),
 CONSTRAINT fk_sesion_usuario FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS intentos_login (
 identificador CHAR(64) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
 cantidad INT UNSIGNED NOT NULL DEFAULT 0,
 ventana_inicio DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT IGNORE INTO categorias(nombre,descripcion) VALUES
('Figuras','Figuras coleccionables y de exhibición'),
('Manga','Volúmenes impresos y novelas ligeras'),
('Accesorios','Llaveros, pines y accesorios'),
('Peluches','Peluches y mascotas de colección'),
('Papelería','Libretas, stickers y artículos de escritorio');
INSERT IGNORE INTO proveedores(nombre,contacto,correo,telefono) VALUES
('Sakura Distribución','Aiko Tanaka','sakura@example.com','555 010 1001'),
('Otaku Express','Ren Ruiz','otaku@example.com','555 010 1002'),
('Kawaii Imports','Mika López','kawaii@example.com','555 010 1003');
INSERT IGNORE INTO productos(sku,nombre,serie,categoria_id,proveedor_id,precio,stock)
SELECT 'NP-001','Figura guardián lunar','Crónicas de la Luna',c.id,p.id,499.00,12 FROM categorias c,proveedores p WHERE c.nombre='Figuras' AND p.nombre='Sakura Distribución';
INSERT IGNORE INTO productos(sku,nombre,serie,categoria_id,proveedor_id,precio,stock)
SELECT 'NP-002','Manga volumen 01','Café de las Estrellas',c.id,p.id,189.00,24 FROM categorias c,proveedores p WHERE c.nombre='Manga' AND p.nombre='Otaku Express';
INSERT IGNORE INTO productos(sku,nombre,serie,categoria_id,proveedor_id,precio,stock)
SELECT 'NP-003','Llavero de gatito espacial','Neko Galaxy',c.id,p.id,89.00,5 FROM categorias c,proveedores p WHERE c.nombre='Accesorios' AND p.nombre='Kawaii Imports';
INSERT IGNORE INTO productos(sku,nombre,serie,categoria_id,proveedor_id,precio,stock)
SELECT 'NP-004','Peluche de zorro sakura','Bosque de Ensueño',c.id,p.id,349.00,3 FROM categorias c,proveedores p WHERE c.nombre='Peluches' AND p.nombre='Kawaii Imports';
INSERT IGNORE INTO productos(sku,nombre,serie,categoria_id,proveedor_id,precio,stock)
SELECT 'NP-005','Set de stickers celestiales','Neko Galaxy',c.id,p.id,59.00,35 FROM categorias c,proveedores p WHERE c.nombre='Papelería' AND p.nombre='Otaku Express';
INSERT IGNORE INTO productos(sku,nombre,serie,categoria_id,proveedor_id,precio,stock)
SELECT 'NP-006','Figura capitana estelar','Crónicas de la Luna',c.id,p.id,599.00,8 FROM categorias c,proveedores p WHERE c.nombre='Figuras' AND p.nombre='Sakura Distribución';
INSERT IGNORE INTO productos(sku,nombre,serie,categoria_id,proveedor_id,precio,stock)
SELECT 'NP-007','Manga volumen 02','Café de las Estrellas',c.id,p.id,199.00,0 FROM categorias c,proveedores p WHERE c.nombre='Manga' AND p.nombre='Otaku Express';
