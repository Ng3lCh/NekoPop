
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
