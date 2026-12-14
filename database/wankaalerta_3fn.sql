-- =============================================================================
-- WankaAlertaDB - Esquema relacional en Tercera Forma Normal (3FN)
-- Motor: Microsoft SQL Server (DESKTOP-I8FB8KB\SQLEXPRESS01)
-- Descripción: Base de datos para monitoreo ciudadano de incidencias en
--              Huancayo y el Valle del Mantaro.
-- =============================================================================

IF DB_ID(N'WankaAlertaDB') IS NULL
BEGIN
    CREATE DATABASE [WankaAlertaDB];
END
GO

USE [WankaAlertaDB];
GO

-- -----------------------------------------------------------------------------
-- 1. Tabla maestra de Usuarios
--    password_hash CHAR(64) almacena el digest SHA-256 hexadecimal (64 chars).
-- -----------------------------------------------------------------------------
IF OBJECT_ID(N'dbo.Usuarios', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Usuarios (
        id INT IDENTITY(1,1) NOT NULL,
        nombre VARCHAR(100) NOT NULL,
        email VARCHAR(120) NOT NULL,
        password_hash CHAR(64) NOT NULL,
        fecha_registro DATETIME NOT NULL CONSTRAINT DF_Usuarios_FechaRegistro DEFAULT GETDATE(),
        CONSTRAINT PK_Usuarios PRIMARY KEY CLUSTERED (id),
        CONSTRAINT UQ_Usuarios_Email UNIQUE (email),
        CONSTRAINT CK_Usuarios_PasswordHash CHECK (LEN(password_hash) = 64)
    );
END
GO

-- -----------------------------------------------------------------------------
-- 2. Tabla maestra de Categorias (3FN)
-- -----------------------------------------------------------------------------
IF OBJECT_ID(N'dbo.Categorias', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Categorias (
        id INT IDENTITY(1,1) NOT NULL,
        nombre VARCHAR(80) NOT NULL,
        descripcion VARCHAR(255) NULL,
        CONSTRAINT PK_Categorias PRIMARY KEY CLUSTERED (id),
        CONSTRAINT UQ_Categorias_Nombre UNIQUE (nombre)
    );
END
GO

-- -----------------------------------------------------------------------------
-- 3. Tabla transaccional de Registros (Incidencias ciudadanas)
--    Sin atributos derivados ni dependencias transitivas (3FN).
-- -----------------------------------------------------------------------------
IF OBJECT_ID(N'dbo.Registros', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Registros (
        id INT IDENTITY(1,1) NOT NULL,
        titulo VARCHAR(150) NOT NULL,
        categoria_id INT NOT NULL,
        distrito VARCHAR(60) NOT NULL,
        descripcion VARCHAR(500) NOT NULL,
        monto DECIMAL(10,2) NOT NULL,
        latitud DECIMAL(9,6) NOT NULL,
        longitud DECIMAL(9,6) NOT NULL,
        imagen_url VARCHAR(300) NULL,
        estado VARCHAR(20) NOT NULL CONSTRAINT DF_Registros_Estado DEFAULT 'Activo',
        usuario_id INT NOT NULL,
        fecha_registro DATETIME NOT NULL CONSTRAINT DF_Registros_FechaRegistro DEFAULT GETDATE(),
        CONSTRAINT PK_Registros PRIMARY KEY CLUSTERED (id),
        CONSTRAINT FK_Registros_Categorias FOREIGN KEY (categoria_id) REFERENCES dbo.Categorias(id),
        CONSTRAINT FK_Registros_Usuarios FOREIGN KEY (usuario_id) REFERENCES dbo.Usuarios(id),
        CONSTRAINT CK_Registros_Monto CHECK (monto >= 0),
        CONSTRAINT CK_Registros_Estado CHECK (estado IN ('Activo', 'Resuelto'))
    );

    CREATE NONCLUSTERED INDEX IX_Registros_CategoriaId ON dbo.Registros(categoria_id);
    CREATE NONCLUSTERED INDEX IX_Registros_Distrito ON dbo.Registros(distrito);
    CREATE NONCLUSTERED INDEX IX_Registros_UsuarioId ON dbo.Registros(usuario_id);
    CREATE NONCLUSTERED INDEX IX_Registros_FechaRegistro ON dbo.Registros(fecha_registro DESC);
END
GO

-- -----------------------------------------------------------------------------
-- 4. Datos semilla iniciales (idempotente)
-- -----------------------------------------------------------------------------

-- 4.1 Categorías exactas sincronizadas con el Backend y Frontend
IF NOT EXISTS (SELECT 1 FROM dbo.Categorias)
BEGIN
    INSERT INTO dbo.Categorias (nombre, descripcion)
    VALUES
        ('Baches y Pistas', 'Deterioro de calzada, hundimientos, baches y fisuras en pistas o veredas.'),
        ('Alumbrado Público', 'Postes sin luminaria, focos averiados y fallas de iluminación pública.'),
        ('Residuos y Limpieza', 'Acumulación de desmonte, residuos sólidos y puntos críticos de limpieza.'),
        ('Agua y Desagüe', 'Fugas de agua potable, aniegos, buzones sin tapa y colapso de redes.'),
        ('Seguridad Vecinal', 'Semáforos averiados, señalización dañada y puntos de riesgo ciudadano.');
END
GO

-- 4.2 Usuarios iniciales (contraseña: 123456 -> SHA-256)
IF NOT EXISTS (SELECT 1 FROM dbo.Usuarios)
BEGIN
    INSERT INTO dbo.Usuarios (nombre, email, password_hash)
    VALUES
        ('Carlos Mendoza', 'carlos@wankaalerta.pe', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92'),
        ('Lucía Paredes', 'lucia@wankaalerta.pe', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92'),
        ('Marco Quispe', 'marco@wankaalerta.pe', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92');
END
GO

-- 4.3 Registros iniciales de ejemplo en Huancayo y Valle del Mantaro
IF NOT EXISTS (SELECT 1 FROM dbo.Registros)
BEGIN
    DECLARE @CatBaches INT = (SELECT id FROM dbo.Categorias WHERE nombre = 'Baches y Pistas');
    DECLARE @CatAlumbrado INT = (SELECT id FROM dbo.Categorias WHERE nombre = 'Alumbrado Público');
    DECLARE @CatResiduos INT = (SELECT id FROM dbo.Categorias WHERE nombre = 'Residuos y Limpieza');
    DECLARE @CatAgua INT = (SELECT id FROM dbo.Categorias WHERE nombre = 'Agua y Desagüe');
    DECLARE @CatSeguridad INT = (SELECT id FROM dbo.Categorias WHERE nombre = 'Seguridad Vecinal');

    DECLARE @UsrCarlos INT = (SELECT id FROM dbo.Usuarios WHERE email = 'carlos@wankaalerta.pe');
    DECLARE @UsrLucia INT = (SELECT id FROM dbo.Usuarios WHERE email = 'lucia@wankaalerta.pe');
    DECLARE @UsrMarco INT = (SELECT id FROM dbo.Usuarios WHERE email = 'marco@wankaalerta.pe');

    INSERT INTO dbo.Registros (
        titulo, categoria_id, distrito, descripcion, monto,
        latitud, longitud, imagen_url, estado, usuario_id, fecha_registro
    )
    VALUES
        (
            'Hundimiento y bache profundo en Av. Ferrocarril',
            @CatBaches,
            'Huancayo Centro',
            'Av. Ferrocarril cuadra 8, frente al mercado',
            4800.00,
            -12.067200,
            -75.207800,
            '/assets/incidencia-default.jpg',
            'Activo',
            @UsrCarlos,
            DATEADD(HOUR, -2, GETDATE())
        ),
        (
            'Poste de alumbrado sin luminaria en parque Tupac Amaru',
            @CatAlumbrado,
            'El Tambo',
            'Jr. Nemesio Raez y Parque Túpac Amaru',
            1950.00,
            -12.053800,
            -75.214500,
            '/assets/incidencia-default.jpg',
            'Activo',
            @UsrLucia,
            DATEADD(HOUR, -6, GETDATE())
        ),
        (
            'Fuga de agua potable y aniego en Av. 9 de Diciembre',
            @CatAgua,
            'Chilca',
            'Av. 9 de Diciembre cuadra 4',
            3200.00,
            -12.081500,
            -75.203100,
            '/assets/incidencia-default.jpg',
            'Resuelto',
            @UsrCarlos,
            DATEADD(HOUR, -26, GETDATE())
        ),
        (
            'Acumulación de desmonte en cruce hacia Pilcomayo',
            @CatResiduos,
            'Pilcomayo',
            'Av. Coronel Santivañez altura puente',
            1400.00,
            -12.050400,
            -75.242200,
            '/assets/incidencia-default.jpg',
            'Activo',
            @UsrMarco,
            DATEADD(HOUR, -48, GETDATE())
        ),
        (
            'Semáforo averiado en intersección Calle Real y Breña',
            @CatSeguridad,
            'Huancayo Centro',
            'Calle Real con Jr. Breña',
            2600.00,
            -12.065100,
            -75.204900,
            '/assets/incidencia-default.jpg',
            'Resuelto',
            @UsrLucia,
            DATEADD(HOUR, -72, GETDATE())
        ),
        (
            'Fisura en vereda escolar I.E. Mariscal Castilla',
            @CatBaches,
            'El Tambo',
            'Av. Mariscal Castilla cuadra 22',
            2100.00,
            -12.047900,
            -75.219800,
            '/assets/incidencia-default.jpg',
            'Activo',
            @UsrCarlos,
            DATEADD(HOUR, -96, GETDATE())
        );
END
GO
