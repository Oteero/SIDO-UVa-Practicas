IF OBJECT_ID('dbo.tipos', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.tipos (
        id INT IDENTITY(1,1) PRIMARY KEY,
        codigo NVARCHAR(40) NOT NULL UNIQUE,
        nombre NVARCHAR(80) NOT NULL,
        descripcion NVARCHAR(250) NOT NULL
    );
END;

IF NOT EXISTS (SELECT 1 FROM dbo.tipos WHERE codigo = 'entrega')
    INSERT INTO dbo.tipos (codigo, nombre, descripcion) VALUES ('entrega', N'Entrega', N'Retrasos, extravíos, paquetes no recibidos o incidencias de transporte.');
IF NOT EXISTS (SELECT 1 FROM dbo.tipos WHERE codigo = 'producto_defectuoso')
    INSERT INTO dbo.tipos (codigo, nombre, descripcion) VALUES ('producto_defectuoso', N'Producto defectuoso', N'Artículos rotos, dañados, incompletos o distintos a lo anunciado.');
IF NOT EXISTS (SELECT 1 FROM dbo.tipos WHERE codigo = 'facturacion')
    INSERT INTO dbo.tipos (codigo, nombre, descripcion) VALUES ('facturacion', N'Facturación', N'Cobros indebidos, reembolsos pendientes, precios o devoluciones.');
IF NOT EXISTS (SELECT 1 FROM dbo.tipos WHERE codigo = 'atencion_recibida')
    INSERT INTO dbo.tipos (codigo, nombre, descripcion) VALUES ('atencion_recibida', N'Atención recibida', N'Trato del soporte, falta de respuesta o cancelaciones mal gestionadas.');
IF NOT EXISTS (SELECT 1 FROM dbo.tipos WHERE codigo = 'problema_tecnico')
    INSERT INTO dbo.tipos (codigo, nombre, descripcion) VALUES ('problema_tecnico', N'Problema técnico', N'Fallos de funcionamiento, calidad o averías al usar el producto o la web.');
IF NOT EXISTS (SELECT 1 FROM dbo.tipos WHERE codigo = 'otros')
    INSERT INTO dbo.tipos (codigo, nombre, descripcion) VALUES ('otros', N'Otros', N'Incidencias generales o comentarios negativos no cubiertos por las categorías anteriores.');

IF OBJECT_ID('dbo.quejas', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.quejas (
        id INT IDENTITY(1,1) PRIMARY KEY,
        codigo_externo NVARCHAR(64) NOT NULL UNIQUE,
        formato NVARCHAR(10) NOT NULL CHECK (formato IN ('texto', 'foto')),
        texto_original NVARCHAR(MAX) NULL,
        url_blob NVARCHAR(300) NULL,
        fecha DATE NULL,
        canal NVARCHAR(80) NULL,
        producto NVARCHAR(120) NULL,
        condicion_foto NVARCHAR(60) NULL,
        idioma_esperado NVARCHAR(16) NULL,
        procesada BIT NOT NULL DEFAULT 0,
        fecha_carga DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
    );
END;

IF OBJECT_ID('dbo.analisis', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.analisis (
        id INT IDENTITY(1,1) PRIMARY KEY,
        id_queja INT NOT NULL UNIQUE REFERENCES dbo.quejas(id) ON DELETE CASCADE,
        texto_extraido NVARCHAR(MAX) NULL,
        idioma NVARCHAR(20) NULL,
        confianza_idioma FLOAT NULL,
        texto_es NVARCHAR(MAX) NULL,
        sentimiento NVARCHAR(20) NULL,
        etiqueta_sentimiento NVARCHAR(20) NULL,
        score_positivo FLOAT NULL,
        score_neutro FLOAT NULL,
        score_negativo FLOAT NULL,
        frases_clave NVARCHAR(MAX) NULL,
        id_tipo INT NULL REFERENCES dbo.tipos(id),
        id_tipo_ia INT NULL REFERENCES dbo.tipos(id),
        metodo_clasificacion NVARCHAR(30) NOT NULL DEFAULT 'reglas',
        tiempo_reglas_ms FLOAT NULL,
        tiempo_ia_ms FLOAT NULL,
        tokens_ia INT NULL,
        fecha_analisis DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
        error NVARCHAR(500) NULL
    );
END;

IF OBJECT_ID('dbo.evaluacion', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.evaluacion (
        id INT IDENTITY(1,1) PRIMARY KEY,
        id_queja INT NOT NULL UNIQUE REFERENCES dbo.quejas(id) ON DELETE CASCADE,
        tipo_correcto NVARCHAR(40) NOT NULL,
        texto_correcto NVARCHAR(MAX) NULL
    );
END;

GO

CREATE OR ALTER VIEW dbo.vw_quejas_powerbi AS
SELECT
    q.id AS id_queja,
    q.codigo_externo,
    q.fecha,
    LEFT(CONVERT(VARCHAR(10), q.fecha, 120), 7) AS anio_mes,
    q.formato,
    CASE WHEN q.formato = 'foto' THEN N'Foto (OCR)' ELSE N'Texto' END AS formato_etiqueta,
    q.canal,
    q.producto,
    q.condicion_foto,
    q.procesada,
    UPPER(COALESCE(a.idioma, 'desc')) AS idioma,
    a.confianza_idioma,
    a.texto_es,
    a.sentimiento,
    COALESCE(a.etiqueta_sentimiento, N'Sin analizar') AS etiqueta_sentimiento,
    CASE WHEN a.sentimiento = 'negative' OR a.etiqueta_sentimiento = N'Negativo' THEN 1 ELSE 0 END AS es_negativa,
    a.score_positivo,
    a.score_neutro,
    a.score_negativo,
    COALESCE(t.codigo, 'sin_clasificar') AS tipo_reglas_codigo,
    COALESCE(t.nombre, N'Sin clasificar') AS tipo_reglas,
    COALESCE(tia.codigo, 'sin_ia') AS tipo_ia_codigo,
    COALESCE(tia.nombre, N'Sin clasificar IA') AS tipo_ia,
    a.metodo_clasificacion,
    a.tiempo_reglas_ms,
    a.tiempo_ia_ms,
    a.tokens_ia,
    ev.tipo_correcto,
    CASE WHEN ev.id IS NOT NULL THEN 1 ELSE 0 END AS en_evaluacion,
    CASE WHEN ev.id IS NOT NULL AND t.codigo = ev.tipo_correcto THEN 1 ELSE 0 END AS acierto_reglas,
    CASE WHEN ev.id IS NOT NULL AND tia.codigo = ev.tipo_correcto THEN 1 ELSE 0 END AS acierto_ia
FROM dbo.quejas q
LEFT JOIN dbo.analisis a ON a.id_queja = q.id
LEFT JOIN dbo.tipos t ON t.id = a.id_tipo
LEFT JOIN dbo.tipos tia ON tia.id = a.id_tipo_ia
LEFT JOIN dbo.evaluacion ev ON ev.id_queja = q.id
WHERE q.procesada = 1;
