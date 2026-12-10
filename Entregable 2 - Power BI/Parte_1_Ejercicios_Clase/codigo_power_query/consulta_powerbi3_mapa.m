// ==============================================================================
// Consultas Power Query (Lenguaje M) para práctica 'PowerBI3_Mapa' (FRUTACOR SA)
// Bloques limpios y documentados para modelo estrella en Power BI Desktop.
// ==============================================================================

// ------------------------------------------------------------------------------
// QUERY 1: Dim_Geografia
// ------------------------------------------------------------------------------
let
    RutaAux = "C:\Users\0teero\OneDrive - UVa\Documentos\Uni\4º Cuarto\1º Cuatri\SIDO\Archivos del campus\Tema 2 - Aplicación Práctica de la Inteligencia de Negocio\PowerBI3_Mapa\Tablas+Auxiliares.xlsx",
    OrigenExcel = Excel.Workbook(File.Contents(RutaAux), null, true),

    // 1. Cargar Datos Geográficos (Fila 0 = encabezados; Filas 1-2 = texto institucional)
    HojaGeografia = OrigenExcel{[Item="Datos Geográficos", Kind="Sheet"]}[Data],
    PromoverEncabezadosGeo = Table.PromoteHeaders(HojaGeografia, [PromoteAllScalars=true]),
    ColsGeo = Table.SelectColumns(PromoverEncabezadosGeo, List.FirstN(Table.ColumnNames(PromoverEncabezadosGeo), 3)),
    RenombrarGeo = Table.RenameColumns(ColsGeo, List.Zip({Table.ColumnNames(ColsGeo), {"Cod_Prov", "Provincia", "Capital_Prov"}})),
    FiltrarEncabezadoBasura = Table.SelectRows(RenombrarGeo, each [Cod_Prov] <> null and Text.Trim(Text.From([Cod_Prov])) <> "" and not Text.StartsWith(Text.From([Cod_Prov]), "Datos elaborados") and Text.Trim(Text.From([Cod_Prov])) <> "FRUTACOR SA" and Text.Trim(Text.From([Cod_Prov])) <> "Cod_Prov"),
    LimpiarGeoTexto = Table.TransformColumns(FiltrarEncabezadoBasura, {{"Cod_Prov", each Text.Trim(Text.From(_)), type text}, {"Provincia", each Text.Trim(Text.From(_)), type text}, {"Capital_Prov", each Text.Trim(Text.From(_)), type text}}),

    // 2. Cargar Tabla Capitales para obtener Latitud y Longitud
    HojaCapitales = OrigenExcel{[Item="Tabla Capitales", Kind="Sheet"]}[Data],
    PromoverEncabezadosCap = Table.PromoteHeaders(HojaCapitales, [PromoteAllScalars=true]),
    ColsCap = Table.SelectColumns(PromoverEncabezadosCap, List.FirstN(Table.ColumnNames(PromoverEncabezadosCap), 3)),
    RenombrarCap = Table.RenameColumns(ColsCap, List.Zip({Table.ColumnNames(ColsCap), {"Capital", "Latitud", "Longitud"}})),
    LimpiarCapTexto = Table.TransformColumns(RenombrarCap, {{"Capital", each Text.Trim(Text.From(_)), type text}}),
    TipoCapitales = Table.TransformColumnTypes(LimpiarCapTexto, {{"Capital", type text}, {"Latitud", type number}, {"Longitud", type number}}),

    // 3. Cruce por Capital de Provincia
    MergeCapitales = Table.NestedJoin(LimpiarGeoTexto, {"Capital_Prov"}, TipoCapitales, {"Capital"}, "GeoCap", JoinKind.LeftOuter),
    ExpandirGeo = Table.ExpandTableColumn(MergeCapitales, "GeoCap", {"Latitud", "Longitud"}, {"Latitud", "Longitud"}),
    AgregarPais = Table.AddColumn(ExpandirGeo, "Pais", each "Argentina", type text),

    TipoGeografiaFinal = Table.TransformColumnTypes(AgregarPais, {
        {"Cod_Prov", type text},
        {"Provincia", type text},
        {"Capital_Prov", type text},
        {"Pais", type text},
        {"Latitud", type number},
        {"Longitud", type number}
    })
in
    TipoGeografiaFinal;


// ------------------------------------------------------------------------------
// QUERY 2: Dim_Productos
// ------------------------------------------------------------------------------
let
    RutaAux = "C:\Users\0teero\OneDrive - UVa\Documentos\Uni\4º Cuarto\1º Cuatri\SIDO\Archivos del campus\Tema 2 - Aplicación Práctica de la Inteligencia de Negocio\PowerBI3_Mapa\Tablas+Auxiliares.xlsx",
    OrigenExcel = Excel.Workbook(File.Contents(RutaAux), null, true),
    HojaProductos = OrigenExcel{[Item="Productos", Kind="Sheet"]}[Data],
    PromoverEncabezadosProd = Table.PromoteHeaders(HojaProductos, [PromoteAllScalars=true]),
    ColsProd = Table.SelectColumns(PromoverEncabezadosProd, List.FirstN(Table.ColumnNames(PromoverEncabezadosProd), 4)),
    RenombrarProd = Table.RenameColumns(ColsProd, List.Zip({Table.ColumnNames(ColsProd), {"Código Producto", "Descripción Producto", "Presentación", "Volumen (cc)"}})),
    FiltrarProdValidos = Table.SelectRows(RenombrarProd, each [Código Producto] <> null and Text.Trim(Text.From([Código Producto])) <> ""),
    TipoProductosFinal = Table.TransformColumnTypes(FiltrarProdValidos, {
        {"Código Producto", type text},
        {"Descripción Producto", type text},
        {"Presentación", type text},
        {"Volumen (cc)", Int64.Type}
    })
in
    TipoProductosFinal;


// ------------------------------------------------------------------------------
// QUERY 3: Dim_Calendario_Mapa
// ------------------------------------------------------------------------------
let
    // Generación de calendario mensual 2023
    ListaFechas = List.Dates(#date(2023, 1, 1), 12, #duration(31, 0, 0, 0)),
    TablaFechas = Table.FromList(ListaFechas, Splitter.SplitByNothing(), {"Fecha_Mes"}),
    AjustarInicioMes = Table.TransformColumns(TablaFechas, {{"Fecha_Mes", Date.StartOfMonth, type date}}),
    EliminarDuplicados = Table.Distinct(AjustarInicioMes),
    AgregarAnio = Table.AddColumn(EliminarDuplicados, "Anio", each Date.Year([Fecha_Mes]), Int64.Type),
    AgregarMesNum = Table.AddColumn(AgregarAnio, "Mes_Num", each Date.Month([Fecha_Mes]), Int64.Type),
    AgregarMesNombre = Table.AddColumn(AgregarMesNum, "Mes_Nombre", each Date.MonthName([Fecha_Mes], "es-ES"), type text),
    AgregarAnioMes = Table.AddColumn(AgregarMesNombre, "Anio_Mes", each Date.ToText([Fecha_Mes], "yyyy-MM"), type text)
in
    AgregarAnioMes;


// ------------------------------------------------------------------------------
// QUERY 4: Fact_Ventas
// ------------------------------------------------------------------------------
let
    RutaCsv = "C:\Users\0teero\OneDrive - UVa\Documentos\Uni\4º Cuarto\1º Cuatri\SIDO\Archivos del campus\Tema 2 - Aplicación Práctica de la Inteligencia de Negocio\PowerBI3_Mapa\Ventas.csv",
    OrigenCsv = Csv.Document(File.Contents(RutaCsv), [Delimiter=";", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromoverEncabezados = Table.PromoteHeaders(OrigenCsv, [PromoteAllScalars=true]),
    ColsFact = Table.SelectColumns(PromoverEncabezados, List.FirstN(Table.ColumnNames(PromoverEncabezados), 4)),
    RenombrarFact = Table.RenameColumns(ColsFact, List.Zip({Table.ColumnNames(ColsFact), {"Cod_Prov", "Mes", "Cantidad de Unidades", "Producto"}})),
    FiltrarFactValidos = Table.SelectRows(RenombrarFact, each [Cod_Prov] <> null and Text.Trim(Text.From([Cod_Prov])) <> ""),

    // Mapeo determinista de texto de mes a fecha
    SepararMesAnio = Table.SplitColumn(FiltrarFactValidos, "Mes", Splitter.SplitTextByDelimiter("-", QuoteStyle.None), {"MesAbrev", "AnioCorto"}),
    AgregarMesNum = Table.AddColumn(SepararMesAnio, "Mes_Num", each
        let m = Text.Lower(Text.Trim([MesAbrev])) in
        if m = "ene" then 1 else
        if m = "feb" then 2 else
        if m = "mar" then 3 else
        if m = "abr" then 4 else
        if m = "may" then 5 else
        if m = "jun" then 6 else
        if m = "jul" then 7 else
        if m = "ago" then 8 else
        if m = "sep" then 9 else
        if m = "oct" then 10 else
        if m = "nov" then 11 else
        if m = "dic" then 12 else null, Int64.Type),
    AgregarFecha = Table.AddColumn(AgregarMesNum, "Fecha_Mes", each #date(2000 + Number.FromText(Text.Trim([AnioCorto])), [Mes_Num], 1), type date),
    QuitarTemporales = Table.RemoveColumns(AgregarFecha, {"MesAbrev", "AnioCorto", "Mes_Num"}),

    TipoFinalFact = Table.TransformColumnTypes(QuitarTemporales, {
        {"Cod_Prov", type text},
        {"Fecha_Mes", type date},
        {"Cantidad de Unidades", Int64.Type},
        {"Producto", type text}
    })
in
    TipoFinalFact;
