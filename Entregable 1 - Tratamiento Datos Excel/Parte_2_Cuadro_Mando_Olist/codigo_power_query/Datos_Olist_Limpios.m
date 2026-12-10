// ============================================================================
// Consulta Power Query (Lenguaje M): Datos_Olist_Limpios
// Asignatura: Sistemas de Información y Dirección de Organizaciones (SIDO - UVa)
// Entregable 1 - Segunda Parte: Flujo ETL completo sobre el dataset Olist
// ============================================================================
// Acciones ETL implementadas:
//   1. Extracción combinada de 6 archivos CSV de origen en un único bloque modular.
//   2. Transformación de tipos numéricos con cultura "en-US" y fechas ISO.
//   3. Eliminación de duplicados en pedidos, clientes, ítems y pagos.
//   4. Resolución de cardinalidad 1:N en pagos (selección del método principal).
//   5. Validación de consistencia (solo pedidos "delivered" con fecha válida >= compra).
//   6. Relleno de nulos en categorías (610 productos) y traducción de faltantes.
//   7. Eliminación de outliers extremos de precio (> 2.000 BRL) y valores inválidos.
//   8. Supresión de columnas técnicas innecesarias y creación de KPIs calculados.
// ============================================================================
let
    // Parámetro de ruta local a la carpeta con los CSV originales (fácil de actualizar)
    RutaCarpeta = "C:\Users\0teero\OneDrive - UVa\Documentos\Uni\4º Cuarto\1º Cuatri\SIDO\Prácticas\Datasets\Olist_ECommerce\",

    // Función auxiliar reutilizable para leer CSVs en UTF-8 y promover cabeceras
    CargarCSV = (nombreArchivo as text) as table =>
        let
            Binario = File.Contents(RutaCarpeta & nombreArchivo),
            Csv = Csv.Document(Binario, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
            ConCabeceras = Table.PromoteHeaders(Csv, [PromoteAllScalars=true])
        in
            ConCabeceras,

    // ------------------------------------------------------------------------
    // 1. LIMPIEZA DE PEDIDOS (olist_orders_dataset.csv)
    // ------------------------------------------------------------------------
    OrdersRaw = CargarCSV("olist_orders_dataset.csv"),
    OrdersSinDup = Table.Distinct(OrdersRaw, {"order_id"}),
    OrdersEntregados = Table.SelectRows(
        OrdersSinDup,
        each [order_status] = "delivered"
            and [order_delivered_customer_date] <> null
            and Text.Trim([order_delivered_customer_date]) <> ""
            and [order_purchase_timestamp] <> null
            and [order_estimated_delivery_date] <> null
    ),
    OrdersFechasTexto = Table.AddColumn(
        Table.AddColumn(
            Table.AddColumn(OrdersEntregados, "Fecha_Compra_Txt", each Text.Start([order_purchase_timestamp], 10), type text),
            "Fecha_Entrega_Txt", each Text.Start([order_delivered_customer_date], 10), type text
        ),
        "Fecha_Estimada_Txt", each Text.Start([order_estimated_delivery_date], 10), type text
    ),
    OrdersTipos = Table.TransformColumnTypes(
        OrdersFechasTexto,
        {
            {"order_id", type text},
            {"customer_id", type text},
            {"Fecha_Compra_Txt", type date},
            {"Fecha_Entrega_Txt", type date},
            {"Fecha_Estimada_Txt", type date}
        },
        "en-US"
    ),
    OrdersRenombrados = Table.RenameColumns(
        OrdersTipos,
        {
            {"Fecha_Compra_Txt", "Fecha_Compra"},
            {"Fecha_Entrega_Txt", "Fecha_Entrega"},
            {"Fecha_Estimada_Txt", "Fecha_Estimada"}
        }
    ),
    OrdersConsistentes = Table.SelectRows(OrdersRenombrados, each [Fecha_Entrega] >= [Fecha_Compra]),
    OrdersLimpios = Table.SelectColumns(
        OrdersConsistentes,
        {"order_id", "customer_id", "Fecha_Compra", "Fecha_Entrega", "Fecha_Estimada"}
    ),

    // ------------------------------------------------------------------------
    // 2. LIMPIEZA Y DEDUPLICACIÓN DE PAGOS (olist_order_payments_dataset.csv)
    //    Evita duplicar el importe de los pedidos pagados con múltiples medios.
    // ------------------------------------------------------------------------
    PaymentsRaw = CargarCSV("olist_order_payments_dataset.csv"),
    PaymentsTipos = Table.TransformColumnTypes(
        PaymentsRaw,
        {
            {"order_id", type text},
            {"payment_sequential", Int64.Type},
            {"payment_type", type text},
            {"payment_installments", Int64.Type},
            {"payment_value", type number}
        },
        "en-US"
    ),
    PaymentsValidos = Table.SelectRows(
        PaymentsTipos,
        each [payment_type] <> null and Text.Trim([payment_type]) <> "" and [payment_type] <> "not_defined"
    ),
    PaymentsOrdenados = Table.Buffer(
        Table.Sort(
            PaymentsValidos,
            {
                {"order_id", Order.Ascending},
                {"payment_value", Order.Descending},
                {"payment_sequential", Order.Ascending}
            }
        )
    ),
    PaymentsPrincipales = Table.Distinct(PaymentsOrdenados, {"order_id"}),
    PaymentsTraducidos = Table.AddColumn(
        PaymentsPrincipales,
        "Metodo_Pago",
        each
            if [payment_type] = "credit_card" then "Tarjeta de crédito"
            else if [payment_type] = "boleto" then "Boleto bancario"
            else if [payment_type] = "voucher" then "Vale / Voucher"
            else if [payment_type] = "debit_card" then "Tarjeta de débito"
            else [payment_type],
        type text
    ),
    PaymentsLimpios = Table.SelectColumns(PaymentsTraducidos, {"order_id", "Metodo_Pago"}),

    // ------------------------------------------------------------------------
    // 3. PRODUCTOS Y TRADUCCIÓN DE CATEGORÍAS
    //    Combina productos con la tabla de traducción y rellena nulos/faltantes.
    // ------------------------------------------------------------------------
    ProductsRaw = Table.Distinct(CargarCSV("olist_products_dataset.csv"), {"product_id"}),
    TransRaw = Table.Distinct(CargarCSV("product_category_name_translation.csv"), {"product_category_name"}),
    ProductsJoin = Table.NestedJoin(
        ProductsRaw, {"product_category_name"},
        TransRaw, {"product_category_name"},
        "Trad", JoinKind.LeftOuter
    ),
    ProductsExpand = Table.ExpandTableColumn(ProductsJoin, "Trad", {"product_category_name_english"}, {"cat_en"}),
    ProductsCat = Table.AddColumn(
        ProductsExpand,
        "Categoria",
        each
            let
                orig = if [product_category_name] = null then "" else Text.Trim([product_category_name]),
                en = if [cat_en] = null then "" else Text.Trim([cat_en])
            in
                if orig = "" then "Sin categoría"
                else if en <> "" then Text.Proper(Text.Replace(en, "_", " "))
                else if orig = "pc_gamer" then "PC Gamer"
                else if orig = "portateis_cozinha_e_preparadores_de_alimentos" then "Pequeños electrodomésticos"
                else Text.Proper(Text.Replace(orig, "_", " ")),
        type text
    ),
    ProductsLimpios = Table.SelectColumns(ProductsCat, {"product_id", "Categoria"}),

    // ------------------------------------------------------------------------
    // 4. CLIENTES Y MAPEO A MACRORREGIONES DE BRASIL
    // ------------------------------------------------------------------------
    CustomersRaw = Table.Distinct(CargarCSV("olist_customers_dataset.csv"), {"customer_id"}),
    CustomersNorm = Table.AddColumn(
        Table.AddColumn(
            CustomersRaw,
            "Ciudad",
            each Text.Proper(Text.Trim([customer_city])),
            type text
        ),
        "Estado",
        each Text.Upper(Text.Trim([customer_state])),
        type text
    ),
    CustomersMacro = Table.AddColumn(
        CustomersNorm,
        "Macroregion",
        each
            if List.Contains({"SP", "RJ", "MG", "ES"}, [Estado]) then "Sudeste"
            else if List.Contains({"RS", "PR", "SC"}, [Estado]) then "Sur"
            else if List.Contains({"BA", "PE", "CE", "MA", "PB", "RN", "AL", "PI", "SE"}, [Estado]) then "Nordeste"
            else if List.Contains({"DF", "GO", "MT", "MS"}, [Estado]) then "Centro-Oeste"
            else if List.Contains({"PA", "AM", "TO", "RO", "AC", "AP", "RR"}, [Estado]) then "Norte"
            else "Otras",
        type text
    ),
    CustomersLimpios = Table.SelectColumns(CustomersMacro, {"customer_id", "Ciudad", "Estado", "Macroregion"}),

    // ------------------------------------------------------------------------
    // 5. LÍNEAS DE PEDIDO (olist_order_items_dataset.csv) Y COMBINACIÓN FINAL
    // ------------------------------------------------------------------------
    ItemsRaw = CargarCSV("olist_order_items_dataset.csv"),
    ItemsTipos = Table.TransformColumnTypes(
        ItemsRaw,
        {
            {"order_id", type text},
            {"order_item_id", Int64.Type},
            {"product_id", type text},
            {"price", type number},
            {"freight_value", type number}
        },
        "en-US"
    ),
    ItemsSinDup = Table.Distinct(ItemsTipos, {"order_id", "order_item_id"}),
    // Eliminación de valores no válidos y outliers extremos (> 2.000 BRL)
    ItemsFiltrados = Table.SelectRows(
        ItemsSinDup,
        each [price] > 0 and [price] <= 2000 and [freight_value] >= 0
    ),
    ItemsBase = Table.SelectColumns(ItemsFiltrados, {"order_id", "order_item_id", "product_id", "price", "freight_value"}),

    // Combinación relacional (Inner con Orders y Payments; LeftOuter con Customers y Products)
    JoinOrders = Table.NestedJoin(ItemsBase, {"order_id"}, OrdersLimpios, {"order_id"}, "Ord", JoinKind.Inner),
    ExpOrders = Table.ExpandTableColumn(JoinOrders, "Ord", {"customer_id", "Fecha_Compra", "Fecha_Entrega", "Fecha_Estimada"}),

    JoinPayments = Table.NestedJoin(ExpOrders, {"order_id"}, PaymentsLimpios, {"order_id"}, "Pay", JoinKind.Inner),
    ExpPayments = Table.ExpandTableColumn(JoinPayments, "Pay", {"Metodo_Pago"}),

    JoinCustomers = Table.NestedJoin(ExpPayments, {"customer_id"}, CustomersLimpios, {"customer_id"}, "Cust", JoinKind.LeftOuter),
    ExpCustomers = Table.ExpandTableColumn(JoinCustomers, "Cust", {"Ciudad", "Estado", "Macroregion"}),

    JoinProducts = Table.NestedJoin(ExpCustomers, {"product_id"}, ProductsLimpios, {"product_id"}, "Prod", JoinKind.LeftOuter),
    ExpProducts = Table.ExpandTableColumn(JoinProducts, "Prod", {"Categoria"}),

    // ------------------------------------------------------------------------
    // 6. COLUMNAS CALCULADAS DE NEGOCIO Y ESQUEMA FINAL (18 COLUMNAS)
    // ------------------------------------------------------------------------
    ConAnio = Table.AddColumn(ExpProducts, "Anio", each Date.Year([Fecha_Compra]), Int64.Type),
    ConAnioMes = Table.AddColumn(ConAnio, "Anio_Mes", each Date.ToText([Fecha_Compra], "yyyy-MM"), type text),
    ConDiasEntrega = Table.AddColumn(ConAnioMes, "Dias_Entrega", each Duration.Days([Fecha_Entrega] - [Fecha_Compra]), Int64.Type),
    ConDiasRetraso = Table.AddColumn(ConDiasEntrega, "Dias_Retraso", each Duration.Days([Fecha_Entrega] - [Fecha_Estimada]), Int64.Type),
    ConEstadoEntrega = Table.AddColumn(ConDiasRetraso, "Estado_Entrega", each if [Dias_Retraso] > 0 then "Con retraso" else "A tiempo", type text),
    ConImporteTotal = Table.AddColumn(ConEstadoEntrega, "Importe_Total", each Number.Round([price] + [freight_value], 2), type number),

    RenombradoFinal = Table.RenameColumns(
        ConImporteTotal,
        {
            {"order_id", "ID_Pedido"},
            {"order_item_id", "Num_Item"},
            {"price", "Precio"},
            {"freight_value", "Coste_Envio"}
        }
    ),
    SeleccionFinal = Table.SelectColumns(
        RenombradoFinal,
        {
            "ID_Pedido",
            "Num_Item",
            "Fecha_Compra",
            "Anio",
            "Anio_Mes",
            "Fecha_Entrega",
            "Fecha_Estimada",
            "Dias_Entrega",
            "Dias_Retraso",
            "Estado_Entrega",
            "Categoria",
            "Metodo_Pago",
            "Ciudad",
            "Estado",
            "Macroregion",
            "Precio",
            "Coste_Envio",
            "Importe_Total"
        }
    ),
    TiposFinales = Table.TransformColumnTypes(
        SeleccionFinal,
        {
            {"ID_Pedido", type text},
            {"Num_Item", Int64.Type},
            {"Fecha_Compra", type date},
            {"Anio", Int64.Type},
            {"Anio_Mes", type text},
            {"Fecha_Entrega", type date},
            {"Fecha_Estimada", type date},
            {"Dias_Entrega", Int64.Type},
            {"Dias_Retraso", Int64.Type},
            {"Estado_Entrega", type text},
            {"Categoria", type text},
            {"Metodo_Pago", type text},
            {"Ciudad", type text},
            {"Estado", type text},
            {"Macroregion", type text},
            {"Precio", type number},
            {"Coste_Envio", type number},
            {"Importe_Total", type number}
        }
    )
in
    TiposFinales
