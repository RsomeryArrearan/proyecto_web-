-- Script de referencia para SQL Server (WankaAlertaDB - 3FN)
-- El script principal versionable se encuentra en database/wankaalerta_3fn.sql

IF DB_ID(N'WankaAlertaDB') IS NULL
BEGIN
    CREATE DATABASE [WankaAlertaDB];
END
GO

USE [WankaAlertaDB];
GO

IF OBJECT_ID(N'dbo.Usuarios', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Usuarios (
        id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        nombre VARCHAR(100) NOT NULL,
        email VARCHAR(120) NOT NULL UNIQUE,
        password_hash CHAR(64) NOT NULL,
        fecha_registro DATETIME NOT NULL CONSTRAINT DF_Usuarios_FechaRegistro DEFAULT GETDATE()
    );
END
GO

IF OBJECT_ID(N'dbo.Categorias', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Categorias (
        id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        nombre VARCHAR(80) NOT NULL UNIQUE,
        descripcion VARCHAR(255) NULL
    );
END
GO

IF OBJECT_ID(N'dbo.Registros', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Registros (
        id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        titulo VARCHAR(150) NOT NULL,
        categoria_id INT NOT NULL,
        distrito VARCHAR(60) NOT NULL,
        descripcion VARCHAR(500) NOT NULL,
        monto DECIMAL(10,2) NOT NULL CHECK (monto >= 0),
        latitud DECIMAL(9,6) NOT NULL,
        longitud DECIMAL(9,6) NOT NULL,
        imagen_url VARCHAR(300) NULL,
        estado VARCHAR(20) NOT NULL CONSTRAINT DF_Registros_Estado DEFAULT 'Activo',
        usuario_id INT NOT NULL,
        fecha_registro DATETIME NOT NULL CONSTRAINT DF_Registros_FechaRegistro DEFAULT GETDATE(),
        CONSTRAINT FK_Registros_Categorias FOREIGN KEY (categoria_id) REFERENCES dbo.Categorias(id),
        CONSTRAINT FK_Registros_Usuarios FOREIGN KEY (usuario_id) REFERENCES dbo.Usuarios(id),
        CONSTRAINT CK_Registros_Estado CHECK (estado IN ('Activo', 'Resuelto'))
    );

    CREATE INDEX IX_Registros_CategoriaId ON dbo.Registros(categoria_id);
    CREATE INDEX IX_Registros_Distrito ON dbo.Registros(distrito);
    CREATE INDEX IX_Registros_UsuarioId ON dbo.Registros(usuario_id);
    CREATE INDEX IX_Registros_FechaRegistro ON dbo.Registros(fecha_registro DESC);
END
GO
