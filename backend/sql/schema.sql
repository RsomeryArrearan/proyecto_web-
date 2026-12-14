-- Script de referencia para SQL Server (WankaAlerta)
-- El backend también crea automáticamente la BD, tablas y datos semilla al iniciar.

IF DB_ID('WankaAlerta') IS NULL
BEGIN
    CREATE DATABASE [WankaAlerta];
END
GO

USE [WankaAlerta];
GO

IF OBJECT_ID('dbo.Categorias', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Categorias (
        id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        nombre NVARCHAR(100) NOT NULL UNIQUE,
        icono NVARCHAR(80) NULL,
        color NVARCHAR(20) NULL
    );
END
GO

IF OBJECT_ID('dbo.Usuarios', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Usuarios (
        id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        nombre NVARCHAR(120) NOT NULL,
        email NVARCHAR(180) NOT NULL UNIQUE,
        password_hash NVARCHAR(255) NOT NULL,
        distrito NVARCHAR(80) NOT NULL CONSTRAINT DF_Usuarios_Distrito DEFAULT N'Huancayo Centro',
        verificado BIT NOT NULL CONSTRAINT DF_Usuarios_Verificado DEFAULT 1,
        created_at DATETIME2 NOT NULL CONSTRAINT DF_Usuarios_CreatedAt DEFAULT SYSUTCDATETIME()
    );
END
GO

IF OBJECT_ID('dbo.Incidencias', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Incidencias (
        id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        titulo NVARCHAR(160) NOT NULL,
        referencia NVARCHAR(255) NOT NULL,
        distrito NVARCHAR(80) NOT NULL,
        categoria_id INT NOT NULL,
        costo_estimado DECIMAL(12, 2) NOT NULL CONSTRAINT DF_Incidencias_Costo DEFAULT 0,
        latitud DECIMAL(9, 6) NOT NULL,
        longitud DECIMAL(9, 6) NOT NULL,
        estado NVARCHAR(20) NOT NULL CONSTRAINT DF_Incidencias_Estado DEFAULT N'Activo',
        prioridad NVARCHAR(20) NOT NULL CONSTRAINT DF_Incidencias_Prioridad DEFAULT N'Normal',
        imagen_url NVARCHAR(500) NULL,
        usuario_id INT NOT NULL,
        created_at DATETIME2 NOT NULL CONSTRAINT DF_Incidencias_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_Incidencias_Categorias FOREIGN KEY (categoria_id) REFERENCES dbo.Categorias(id),
        CONSTRAINT FK_Incidencias_Usuarios FOREIGN KEY (usuario_id) REFERENCES dbo.Usuarios(id),
        CONSTRAINT CK_Incidencias_Estado CHECK (estado IN (N'Activo', N'Resuelto')),
        CONSTRAINT CK_Incidencias_Prioridad CHECK (prioridad IN (N'Crítica', N'Normal')),
        CONSTRAINT CK_Incidencias_Costo CHECK (costo_estimado >= 0)
    );

    CREATE INDEX IX_Incidencias_CategoriaId ON dbo.Incidencias(categoria_id);
    CREATE INDEX IX_Incidencias_Distrito ON dbo.Incidencias(distrito);
    CREATE INDEX IX_Incidencias_UsuarioId ON dbo.Incidencias(usuario_id);
    CREATE INDEX IX_Incidencias_CreatedAt ON dbo.Incidencias(created_at DESC);
END
GO
