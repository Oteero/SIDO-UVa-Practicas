/*
========================================================================================
PROYECTO: SIDO - Entregable 2 (Power BI) - Universidad de Valladolid
AUTOR: Sergio Otero García (worker-etl)
DESCRIPCIÓN: Consultas ETL en Lenguaje M (Power Query) para Olist E-Commerce.
ESTRUCTURA DEL MODELO EN ESTRELLA:
  1. Param_RutaCarpeta  (Parámetro de ruta a los CSVs crudos)
  2. Dim_Calendario     (Fechas continuas 2016-09-01 a 2018-10-31 en español)
  3. Dim_Productos      (32.951 productos con traducciones, imputación de peso y segmento)
  4. Dim_Clientes       (99.441 clientes con centroides de geolocalización filtrados y macroregiones)
  5. Dim_Vendedores     (3.095 vendedores con macroregiones y normalización)
  6. Fact_Ventas        (110.071 líneas de venta entregadas con KPIs logísticos y reseñas)
========================================================================================
*/

// =====================================================================================
// BLOQUE 1: PARÁMETRO DE RUTA DE ARCHIVOS CRUDOS
// Nombre de consulta: Param_RutaCarpeta
// =====================================================================================
let
    Param_RutaCarpeta = "C:\Users\0teero\OneDrive - UVa\Documentos\Uni\4º Cuarto\1º Cuatri\SIDO\Prácticas\Datasets\Olist_ECommerce" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
in
    Param_RutaCarpeta;


// =====================================================================================
// BLOQUE 2: TABLA DIM_CALENDARIO
// Nombre de consulta: Dim_Calendario
// Clave primaria: [Fecha] (date)
// =====================================================================================
let
    FechaInicio = #date(2016, 9, 1),
    FechaFin = #date(2018, 10, 31),
    TotalDias = Duration.Days(FechaFin - FechaInicio) + 1,
    ListaFechas = List.Dates(FechaInicio, TotalDias, #duration(1, 0, 0, 0)),
    TablaBase = Table.FromList(ListaFechas, Splitter.SplitByNothing(), {"Fecha"}, null, ExtraValues.Error),
    TipoFecha = Table.TransformColumnTypes(TablaBase, {{"Fecha", type date}}),
    
    // Columnas de calendario
    ColAnio = Table.AddColumn(TipoFecha, "Anio", each Date.Year([Fecha]), Int64.Type),
    ColTrimestre = Table.AddColumn(ColAnio, "Trimestre", each "T" & Text.From(Date.QuarterOfYear([Fecha])), type text),
    ColMesNum = Table.AddColumn(ColTrimestre, "Mes_Num", each Date.Month([Fecha]), Int64.Type),
    ColMesNombre = Table.AddColumn(ColMesNum, "Mes_Nombre", each 
        let m = [Mes_Num] in
        if m = 1 then "Enero" else if m = 2 then "Febrero" else if m = 3 then "Marzo"
        else if m = 4 then "Abril" else if m = 5 then "Mayo" else if m = 6 then "Junio"
        else if m = 7 then "Julio" else if m = 8 then "Agosto" else if m = 9 then "Septiembre"
        else if m = 10 then "Octubre" else if m = 11 then "Noviembre" else "Diciembre",
        type text
    ),
    ColAnioMes = Table.AddColumn(ColMesNombre, "Anio_Mes", each Date.ToText([Fecha], "yyyy-MM"), type text),
    ColDiaSemana = Table.AddColumn(ColAnioMes, "Dia_Semana", each 
        let d = Date.DayOfWeek([Fecha], Day.Monday) in
        if d = 0 then "Lunes" else if d = 1 then "Martes" else if d = 2 then "Miércoles"
        else if d = 3 then "Jueves" else if d = 4 then "Viernes" else if d = 5 then "Sábado"
        else "Domingo",
        type text
    ),
    ColEsFinSemana = Table.AddColumn(ColDiaSemana, "Es_Fin_Semana", each if [Dia_Semana] = "Sábado" or [Dia_Semana] = "Domingo" then "Sí" else "No", type text)
in
    ColEsFinSemana;


// =====================================================================================
// BLOQUE 3: TABLA DIM_PRODUCTOS
// Nombre de consulta: Dim_Productos
// Clave primaria: [product_id] (text)
// =====================================================================================
let
    // 1. Cargar archivo de traducciones
    OrigenTraduccion = Csv.Document(File.Contents(Param_RutaCarpeta & "\product_category_name_translation.csv"), [Delimiter=",", Columns=2, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    EncabezadosTraduccion = Table.PromoteHeaders(OrigenTraduccion, [PromoteAllScalars=true]),
    TraduccionRenombrada = Table.RenameColumns(EncabezadosTraduccion, {{"product_category_name", "cat_pt"}, {"product_category_name_english", "cat_en"}}),

    // 2. Cargar catálogo de productos
    OrigenProductos = Csv.Document(File.Contents(Param_RutaCarpeta & "\olist_products_dataset.csv"), [Delimiter=",", Columns=9, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    EncabezadosProductos = Table.PromoteHeaders(OrigenProductos, [PromoteAllScalars=true]),
    ProdDeduplicados = Table.Distinct(EncabezadosProductos, {"product_id"}),
    TiposProductos = Table.TransformColumnTypes(ProdDeduplicados, {{"product_weight_g", type number}}, "en-US"),

    // 3. Combinar con traducciones (Left Outer)
    MergeTraduccion = Table.NestedJoin(TiposProductos, {"product_category_name"}, TraduccionRenombrada, {"cat_pt"}, "Trad", JoinKind.LeftOuter),
    ExpandirTraduccion = Table.ExpandTableColumn(MergeTraduccion, "Trad", {"cat_en"}, {"cat_en"}),

    // 4. Limpieza y estandarización de categorías
    ColCategoria = Table.AddColumn(ExpandirTraduccion, "Categoria", each 
        let raw = [product_category_name], en = [cat_en] in
        if raw = null or raw = "" then "Sin categoría"
        else if raw = "pc_gamer" then "PC Gamer"
        else if raw = "portateis_cozinha_e_preparadores_de_alimentos" then "Pequeños electrodomésticos"
        else if en <> null and en <> "" then Text.Proper(Text.Replace(en, "_", " "))
        else Text.Proper(Text.Replace(raw, "_", " ")),
        type text
    ),

    // 5. Imputar pesos nulos con la mediana calculada (700 g)
    ColPeso = Table.AddColumn(ColCategoria, "Peso_g", each 
        if [product_weight_g] = null or [product_weight_g] <= 0 then 700 else [product_weight_g], 
        Int64.Type
    ),

    // 6. Asignar segmento logístico de peso
    ColSegmentoPeso = Table.AddColumn(ColPeso, "Segmento_Peso", each 
        if [Peso_g] <= 500 then "Ligero (<= 500 g)"
        else if [Peso_g] <= 3000 then "Medio (501-3000 g)"
        else "Pesado (> 3000 g)",
        type text
    ),

    ColumnasFinalesProd = Table.SelectColumns(ColSegmentoPeso, {"product_id", "Categoria", "Peso_g", "Segmento_Peso"})
in
    ColumnasFinalesProd;


// =====================================================================================
// BLOQUE 4: TABLA DIM_CLIENTES
// Nombre de consulta: Dim_Clientes
// Clave primaria: [customer_id] (text)
// =====================================================================================
let
    // 1. Geolocalización limpia y centroides
    OrigenGeo = Csv.Document(File.Contents(Param_RutaCarpeta & "\olist_geolocation_dataset.csv"), [Delimiter=",", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    EncabezadosGeo = Table.PromoteHeaders(OrigenGeo, [PromoteAllScalars=true]),
    TiposGeo = Table.TransformColumnTypes(EncabezadosGeo, {{"geolocation_lat", type number}, {"geolocation_lng", type number}}, "en-US"),
    FiltrarBrasil = Table.SelectRows(TiposGeo, each [geolocation_lat] >= -34 and [geolocation_lat] <= 6 and [geolocation_lng] >= -74 and [geolocation_lng] <= -34),
    GeoDeduplicado = Table.Distinct(FiltrarBrasil, {"geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng", "geolocation_state"}),

    // Centroides por prefijo postal (media aritmética)
    CentroidesZip = Table.Group(GeoDeduplicado, {"geolocation_zip_code_prefix"}, {
        {"Latitud", each Number.Round(List.Average([geolocation_lat]), 6), type number},
        {"Longitud", each Number.Round(List.Average([geolocation_lng]), 6), type number}
    }),

    // Centroides de respaldo por estado UF
    CentroidesUF = Table.Group(GeoDeduplicado, {"geolocation_state"}, {
        {"Lat_UF", each Number.Round(List.Average([geolocation_lat]), 6), type number},
        {"Lng_UF", each Number.Round(List.Average([geolocation_lng]), 6), type number}
    }),

    // 2. Cargar clientes
    OrigenClientes = Csv.Document(File.Contents(Param_RutaCarpeta & "\olist_customers_dataset.csv"), [Delimiter=",", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    EncabezadosClientes = Table.PromoteHeaders(OrigenClientes, [PromoteAllScalars=true]),
    ClientesDeduplicados = Table.Distinct(EncabezadosClientes, {"customer_id"}),

    // 3. Unir centroides de código postal (Left Outer)
    MergeZip = Table.NestedJoin(ClientesDeduplicados, {"customer_zip_code_prefix"}, CentroidesZip, {"geolocation_zip_code_prefix"}, "GeoZip", JoinKind.LeftOuter),
    ExpandirZip = Table.ExpandTableColumn(MergeZip, "GeoZip", {"Latitud", "Longitud"}, {"Lat_Zip", "Lng_Zip"}),

    // 4. Unir centroides de respaldo de UF (Left Outer)
    MergeUF = Table.NestedJoin(ExpandirZip, {"customer_state"}, CentroidesUF, {"geolocation_state"}, "GeoUF", JoinKind.LeftOuter),
    ExpandirUF = Table.ExpandTableColumn(MergeUF, "GeoUF", {"Lat_UF", "Lng_UF"}, {"Lat_UF", "Lng_UF"}),

    // 5. Coalescencia de coordenadas (fallback)
    ColLat = Table.AddColumn(ExpandirUF, "Latitud", each if [Lat_Zip] <> null then [Lat_Zip] else [Lat_UF], type number),
    ColLng = Table.AddColumn(ColLat, "Longitud", each if [Lng_Zip] <> null then [Lng_Zip] else [Lng_UF], type number),

    // 6. Normalización geográfica
    ColCiudad = Table.AddColumn(ColLng, "Ciudad", each Text.Proper([customer_city]), type text),
    ColEstadoUF = Table.AddColumn(ColCiudad, "Estado_UF", each Text.Upper([customer_state]), type text),
    ColPais = Table.AddColumn(ColEstadoUF, "Pais", each "Brasil", type text),

    // Mapeo de estados y macroregiones
    ColInfoEstado = Table.AddColumn(ColPais, "Estado_Nombre", each 
        let uf = [Estado_UF] in
        if uf = "AC" then "Acre" else if uf = "AL" then "Alagoas" else if uf = "AP" then "Amapá"
        else if uf = "AM" then "Amazonas" else if uf = "BA" then "Bahia" else if uf = "CE" then "Ceará"
        else if uf = "DF" then "Distrito Federal" else if uf = "ES" then "Espírito Santo" else if uf = "GO" then "Goiás"
        else if uf = "MA" then "Maranhão" else if uf = "MT" then "Mato Grosso" else if uf = "MS" then "Mato Grosso do Sul"
        else if uf = "MG" then "Minas Gerais" else if uf = "PA" then "Pará" else if uf = "PB" then "Paraíba"
        else if uf = "PR" then "Paraná" else if uf = "PE" then "Pernambuco" else if uf = "PI" then "Piauí"
        else if uf = "RJ" then "Rio de Janeiro" else if uf = "RN" then "Rio Grande do Norte" else if uf = "RS" then "Rio Grande do Sul"
        else if uf = "RO" then "Rondônia" else if uf = "RR" then "Roraima" else if uf = "SC" then "Santa Catarina"
        else if uf = "SP" then "São Paulo" else if uf = "SE" then "Sergipe" else if uf = "TO" then "Tocantins"
        else uf, type text
    ),
    ColMacroregion = Table.AddColumn(ColInfoEstado, "Macroregion", each 
        let uf = [Estado_UF] in
        if List.Contains({"SP", "RJ", "MG", "ES"}, uf) then "Sudeste"
        else if List.Contains({"PR", "RS", "SC"}, uf) then "Sur"
        else if List.Contains({"BA", "CE", "PE", "MA", "PB", "RN", "AL", "PI", "SE"}, uf) then "Nordeste"
        else if List.Contains({"GO", "MT", "MS", "DF"}, uf) then "Centro-Oeste"
        else if List.Contains({"PA", "AM", "RO", "TO", "AC", "AP", "RR"}, uf) then "Norte"
        else "Desconocido", type text
    ),

    ColumnasFinalesClientes = Table.SelectColumns(ColMacroregion, {"customer_id", "Ciudad", "Estado_UF", "Estado_Nombre", "Pais", "Macroregion", "Latitud", "Longitud"})
in
    ColumnasFinalesClientes;


// =====================================================================================
// BLOQUE 5: TABLA DIM_VENDEDORES
// Nombre de consulta: Dim_Vendedores
// Clave primaria: [seller_id] (text)
// =====================================================================================
let
    OrigenVendedores = Csv.Document(File.Contents(Param_RutaCarpeta & "\olist_sellers_dataset.csv"), [Delimiter=",", Columns=4, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    EncabezadosVendedores = Table.PromoteHeaders(OrigenVendedores, [PromoteAllScalars=true]),
    VendedoresDeduplicados = Table.Distinct(EncabezadosVendedores, {"seller_id"}),

    ColCiudadVendedor = Table.AddColumn(VendedoresDeduplicados, "Ciudad_Vendedor", each Text.Proper([seller_city]), type text),
    ColEstadoVendedor = Table.AddColumn(ColCiudadVendedor, "Estado_Vendedor", each Text.Upper([seller_state]), type text),
    ColMacroVendedor = Table.AddColumn(ColEstadoVendedor, "Macroregion_Vendedor", each 
        let uf = [Estado_Vendedor] in
        if List.Contains({"SP", "RJ", "MG", "ES"}, uf) then "Sudeste"
        else if List.Contains({"PR", "RS", "SC"}, uf) then "Sur"
        else if List.Contains({"BA", "CE", "PE", "MA", "PB", "RN", "AL", "PI", "SE"}, uf) then "Nordeste"
        else if List.Contains({"GO", "MT", "MS", "DF"}, uf) then "Centro-Oeste"
        else if List.Contains({"PA", "AM", "RO", "TO", "AC", "AP", "RR"}, uf) then "Norte"
        else "Desconocido", type text
    ),

    ColumnasFinalesVendedores = Table.SelectColumns(ColMacroVendedor, {"seller_id", "Ciudad_Vendedor", "Estado_Vendedor", "Macroregion_Vendedor"})
in
    ColumnasFinalesVendedores;


// =====================================================================================
// BLOQUE 6: TABLA FACT_VENTAS
// Nombre de consulta: Fact_Ventas
// Clave primaria compuesta: [ID_Pedido], [Num_Item]
// Relaciones:
//   Fact_Ventas[Fecha_Compra]   * -> 1 Dim_Calendario[Fecha]
//   Fact_Ventas[customer_id]    * -> 1 Dim_Clientes[customer_id]
//   Fact_Ventas[product_id]     * -> 1 Dim_Productos[product_id]
//   Fact_Ventas[seller_id]      * -> 1 Dim_Vendedores[seller_id]
// =====================================================================================
let
    // 1. Filtrar Orders entregados válidos
    OrigenOrders = Csv.Document(File.Contents(Param_RutaCarpeta & "\olist_orders_dataset.csv"), [Delimiter=",", Columns=8, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    EncabezadosOrders = Table.PromoteHeaders(OrigenOrders, [PromoteAllScalars=true]),
    OrdersEntregados = Table.SelectRows(EncabezadosOrders, each [order_status] = "delivered" and [order_delivered_customer_date] <> null and [order_delivered_customer_date] <> ""),
    ColFechaCompra = Table.AddColumn(OrdersEntregados, "Fecha_Compra", each Date.FromText(Text.Start([order_purchase_timestamp], 10)), type date),
    ColFechaEntrega = Table.AddColumn(ColFechaCompra, "Fecha_Entrega", each Date.FromText(Text.Start([order_delivered_customer_date], 10)), type date),
    ColFechaEstimada = Table.AddColumn(ColFechaEntrega, "Fecha_Estimada", each Date.FromText(Text.Start([order_estimated_delivery_date], 10)), type date),
    OrdersValidos = Table.SelectRows(ColFechaEstimada, each [Fecha_Entrega] >= [Fecha_Compra]),
    OrdersFinal = Table.SelectColumns(OrdersValidos, {"order_id", "customer_id", "Fecha_Compra", "Fecha_Entrega", "Fecha_Estimada"}),

    // 2. Deduplicar pagos 1:N por order_id (mayor importe, desempate menor secuencial)
    OrigenPagos = Csv.Document(File.Contents(Param_RutaCarpeta & "\olist_order_payments_dataset.csv"), [Delimiter=",", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    EncabezadosPagos = Table.PromoteHeaders(OrigenPagos, [PromoteAllScalars=true]),
    PagosValidos = Table.SelectRows(EncabezadosPagos, each [payment_type] <> "not_defined" and [payment_type] <> null and [payment_type] <> ""),
    TiposPagos = Table.TransformColumnTypes(PagosValidos, {{"payment_value", type number}, {"payment_sequential", Int64.Type}, {"payment_installments", Int64.Type}}, "en-US"),
    OrdenPagos = Table.Sort(TiposPagos, {{"order_id", Order.Ascending}, {"payment_value", Order.Descending}, {"payment_sequential", Order.Ascending}}),
    PagosDeduplicados = Table.Distinct(OrdenPagos, {"order_id"}),
    ColMetodoPago = Table.AddColumn(PagosDeduplicados, "Metodo_Pago", each 
        let pt = [payment_type] in
        if pt = "credit_card" then "Tarjeta de crédito"
        else if pt = "boleto" then "Boleto bancario"
        else if pt = "voucher" then "Vale / Voucher"
        else if pt = "debit_card" then "Tarjeta de débito"
        else pt, type text
    ),
    ColCuotas = Table.AddColumn(ColMetodoPago, "Cuotas_Pago", each if [payment_installments] = null or [payment_installments] < 1 then 1 else [payment_installments], Int64.Type),
    PagosFinal = Table.SelectColumns(ColCuotas, {"order_id", "Metodo_Pago", "Cuotas_Pago"}),

    // 3. Deduplicar reseñas 1:N por order_id (más reciente)
    OrigenResenas = Csv.Document(File.Contents(Param_RutaCarpeta & "\olist_order_reviews_dataset.csv"), [Delimiter=",", Columns=7, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    EncabezadosResenas = Table.PromoteHeaders(OrigenResenas, [PromoteAllScalars=true]),
    OrdenResenas = Table.Sort(EncabezadosResenas, {{"order_id", Order.Ascending}, {"review_creation_date", Order.Descending}, {"review_answer_timestamp", Order.Descending}}),
    ResenasDeduplicadas = Table.Distinct(OrdenResenas, {"order_id"}),
    TiposResenas = Table.TransformColumnTypes(ResenasDeduplicadas, {{"review_score", Int64.Type}}),
    ColSentimiento = Table.AddColumn(TiposResenas, "Sentimiento_Resena", each 
        if [review_score] = 5 then "Promotor (5)"
        else if [review_score] = 4 then "Pasivo (4)"
        else if [review_score] <> null then "Detractor (1-3)"
        else "Sin reseña", type text
    ),
    ResenasFinal = Table.RenameColumns(Table.SelectColumns(ColSentimiento, {"order_id", "review_score", "Sentimiento_Resena"}), {{"review_score", "Review_Score"}}),

    // 4. Cargar Order Items y filtrar outliers
    OrigenItems = Csv.Document(File.Contents(Param_RutaCarpeta & "\olist_order_items_dataset.csv"), [Delimiter=",", Columns=7, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    EncabezadosItems = Table.PromoteHeaders(OrigenItems, [PromoteAllScalars=true]),
    TiposItems = Table.TransformColumnTypes(EncabezadosItems, {{"order_item_id", Int64.Type}, {"price", type number}, {"freight_value", type number}}, "en-US"),
    ItemsDeduplicados = Table.Distinct(TiposItems, {"order_id", "order_item_id"}),
    ItemsValidos = Table.SelectRows(ItemsDeduplicados, each [price] > 0 and [price] <= 2000 and [freight_value] >= 0),

    // 5. Uniones e integración de hechos
    MergeOrders = Table.NestedJoin(ItemsValidos, {"order_id"}, OrdersFinal, {"order_id"}, "Order", JoinKind.Inner),
    ExpandirOrders = Table.ExpandTableColumn(MergeOrders, "Order", {"customer_id", "Fecha_Compra", "Fecha_Entrega", "Fecha_Estimada"}, {"customer_id", "Fecha_Compra", "Fecha_Entrega", "Fecha_Estimada"}),

    MergePagos = Table.NestedJoin(ExpandirOrders, {"order_id"}, PagosFinal, {"order_id"}, "Pago", JoinKind.Inner),
    ExpandirPagos = Table.ExpandTableColumn(MergePagos, "Pago", {"Metodo_Pago", "Cuotas_Pago"}, {"Metodo_Pago", "Cuotas_Pago"}),

    MergeResenas = Table.NestedJoin(ExpandirPagos, {"order_id"}, ResenasFinal, {"order_id"}, "Resena", JoinKind.LeftOuter),
    ExpandirResenas = Table.ExpandTableColumn(MergeResenas, "Resena", {"Review_Score", "Sentimiento_Resena"}, {"Review_Score", "Sentimiento_Resena_Raw"}),

    // Reemplazar nulos de reseña
    ColSentimientoFinal = Table.AddColumn(ExpandirResenas, "Sentimiento_Resena", each if [Sentimiento_Resena_Raw] = null then "Sin reseña" else [Sentimiento_Resena_Raw], type text),

    // 6. Columnas calculadas de negocio
    ColPrecio = Table.AddColumn(ColSentimientoFinal, "Precio", each Number.Round([price], 2), type number),
    ColCosteEnvio = Table.AddColumn(ColPrecio, "Coste_Envio", each Number.Round([freight_value], 2), type number),
    ColImporteTotal = Table.AddColumn(ColCosteEnvio, "Importe_Total", each Number.Round([Precio] + [Coste_Envio], 2), type number),

    ColDiasEntrega = Table.AddColumn(ColImporteTotal, "Dias_Entrega", each Duration.Days([Fecha_Entrega] - [Fecha_Compra]), Int64.Type),
    ColDiasRetraso = Table.AddColumn(ColDiasEntrega, "Dias_Retraso", each Duration.Days([Fecha_Entrega] - [Fecha_Estimada]), Int64.Type),
    ColEstadoEntrega = Table.AddColumn(ColDiasRetraso, "Estado_Entrega", each if [Dias_Retraso] > 0 then "Con retraso" else "A tiempo", type text),
    ColNumItem = Table.AddColumn(ColEstadoEntrega, "Num_Item", each [order_item_id], Int64.Type),
    ColIDPedido = Table.AddColumn(ColNumItem, "ID_Pedido", each [order_id], type text),

    // 7. Selección y ordenación final de columnas de la tabla de hechos
    ColumnasFinalesFact = Table.SelectColumns(ColIDPedido, {
        "ID_Pedido", "Num_Item", "Fecha_Compra", "customer_id", "product_id", "seller_id",
        "Precio", "Coste_Envio", "Importe_Total", "Dias_Entrega", "Dias_Retraso",
        "Estado_Entrega", "Metodo_Pago", "Cuotas_Pago", "Review_Score", "Sentimiento_Resena"
    })
in
    ColumnasFinalesFact;
