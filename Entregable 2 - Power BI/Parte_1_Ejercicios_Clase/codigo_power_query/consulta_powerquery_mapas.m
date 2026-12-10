// Consulta Power Query (Lenguaje M) para práctica 'PowerQuery_y_Mapas'
// Permite importar, limpiar y cruzar Población.csv y Población.xlsx en Power BI Desktop.

let
    // 1. Origen CSV Población
    RutaCsv = "C:\Users\0teero\OneDrive - UVa\Documentos\Uni\4º Cuarto\1º Cuatri\SIDO\Archivos del campus\Tema 2 - Aplicación Práctica de la Inteligencia de Negocio\PowerQuery_y_Mapas\Población.csv",
    OrigenCsv = Csv.Document(File.Contents(RutaCsv), [Delimiter=";", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromoverEncabezadosCsv = Table.PromoteHeaders(OrigenCsv, [PromoteAllScalars=true]),
    QuitarColumnasInnecesariasCsv = Table.RemoveColumns(PromoverEncabezadosCsv, {"Columna 1"}),
    FiltrarFilasBasuraCsv = Table.SelectRows(QuitarColumnasInnecesariasCsv, each not Text.StartsWith([Provincia], "Los datos de") and not Text.StartsWith([Provincia], "estar desactualizados")),
    CambiarTipoCsv = Table.TransformColumnTypes(FiltrarFilasBasuraCsv, {{"Provincia", type text}, {"Población", Int64.Type}}),

    // 2. Origen Excel Población.xlsx
    RutaXlsx = "C:\Users\0teero\OneDrive - UVa\Documentos\Uni\4º Cuarto\1º Cuatri\SIDO\Archivos del campus\Tema 2 - Aplicación Práctica de la Inteligencia de Negocio\PowerQuery_y_Mapas\Población.xlsx",
    OrigenXlsx = Excel.Workbook(File.Contents(RutaXlsx), null, true),
    
    // Hoja Provincias_Parcial
    HojaProvincias = OrigenXlsx{[Item="Provincias_Parcial", Kind="Sheet"]}[Data],
    EncabezadosProvincias = Table.PromoteHeaders(HojaProvincias, [PromoteAllScalars=true]),
    TipoProvincias = Table.TransformColumnTypes(EncabezadosProvincias, {{"País", type text}, {"Provincia", type text}, {"Capital", type text}}),

    // Hoja Capitales_Geog
    HojaCapitales = OrigenXlsx{[Item="Capitales_Geog", Kind="Sheet"]}[Data],
    EncabezadosCapitales = Table.PromoteHeaders(HojaCapitales, [PromoteAllScalars=true]),
    TipoCapitales = Table.TransformColumnTypes(EncabezadosCapitales, {{"Ciudad", type text}, {"Latitud", type number}, {"Longitud", type number}}),

    // 3. Combinación (Merge) de Provincias con Población
    MergePoblacion = Table.NestedJoin(TipoProvincias, {"Provincia"}, CambiarTipoCsv, {"Provincia"}, "PobData", JoinKind.LeftOuter),
    ExpandirPoblacion = Table.ExpandTableColumn(MergePoblacion, "PobData", {"Población"}, {"Poblacion"}),

    // 4. Combinación (Merge) con Coordenadas Geográficas de Capitales
    MergeGeog = Table.NestedJoin(ExpandirPoblacion, {"Capital"}, TipoCapitales, {"Ciudad"}, "GeogData", JoinKind.LeftOuter),
    ExpandirGeog = Table.ExpandTableColumn(MergeGeog, "GeogData", {"Latitud", "Longitud"}, {"Latitud", "Longitud"}),

    // 5. Tipado final y ordenación de columnas
    ResultadoFinal = Table.TransformColumnTypes(ExpandirGeog, {
        {"País", type text},
        {"Provincia", type text},
        {"Capital", type text},
        {"Poblacion", Int64.Type},
        {"Latitud", type number},
        {"Longitud", type number}
    })
in
    ResultadoFinal
