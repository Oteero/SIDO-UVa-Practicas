// ============================================================================
// Consulta Power Query (Lenguaje M): PowerBI_Inicio (Operaciones+Inmobiliarias.csv)
// Asignatura: SIDO (Universidad de Valladolid)
// ============================================================================
// Limpieza aplicada:
//   1. Lectura UTF-8 con delimitador coma y promoción de cabeceras.
//   2. Tipado de Fecha (cultura "es-ES", formato d/m/yyyy) y Precio (USD).
//   3. Eliminación de 33 filas duplicadas exactas (168 -> 135 operaciones únicas).
//   4. Enriquecimiento geográfico (columna Pais) y temporal (Anio, Mes_Num, Anio_Mes).
// ============================================================================
let
    RutaArchivo = "C:\Users\0teero\OneDrive - UVa\Documentos\Uni\4º Cuarto\1º Cuatri\SIDO\Archivos del campus\Tema 2 - Aplicación Práctica de la Inteligencia de Negocio\Operaciones+Inmobiliarias.csv",
    Origen = Csv.Document(File.Contents(RutaArchivo), [Delimiter=",", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    CabecerasPromovidas = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),
    TiposIniciales = Table.TransformColumnTypes(
        CabecerasPromovidas,
        {
            {"Fecha", type date},
            {"Operación", type text},
            {"Propiedad", type text},
            {"Ciudad", type text},
            {"Precio (USD)", Int64.Type}
        },
        "es-ES"
    ),
    SinEspacios = Table.TransformColumns(
        TiposIniciales,
        {
            {"Operación", each Text.Trim(_), type text},
            {"Propiedad", each Text.Trim(_), type text},
            {"Ciudad", each Text.Trim(_), type text}
        }
    ),
    SinDuplicados = Table.Distinct(SinEspacios),
    ConPais = Table.AddColumn(
        SinDuplicados,
        "Pais",
        each
            if [Ciudad] = "Londres" then "Reino Unido"
            else if [Ciudad] = "París" then "Francia"
            else if [Ciudad] = "Ámsterdam" then "Países Bajos"
            else if [Ciudad] = "Berlín" then "Alemania"
            else if [Ciudad] = "Barcelona" or [Ciudad] = "Madrid" then "España"
            else if [Ciudad] = "Roma" then "Italia"
            else "Europa",
        type text
    ),
    ConAnio = Table.AddColumn(ConPais, "Anio", each Date.Year([Fecha]), Int64.Type),
    ConMesNum = Table.AddColumn(ConAnio, "Mes_Num", each Date.Month([Fecha]), Int64.Type),
    ConAnioMes = Table.AddColumn(ConMesNum, "Anio_Mes", each Date.ToText([Fecha], "yyyy-MM"), type text),
    Renombrado = Table.RenameColumns(
        ConAnioMes,
        {
            {"Operación", "Operacion"},
            {"Precio (USD)", "Precio_USD"}
        }
    ),
    Ordenado = Table.Sort(Renombrado, {{"Fecha", Order.Ascending}, {"Ciudad", Order.Ascending}})
in
    Ordenado
