let
    Origen = Sql.Database("sql-sido-bec-sog26.database.windows.net", "sqldb-quejas-uva"),
    Vista = Origen{[Schema="dbo", Item="vw_quejas_powerbi"]}[Data],
    TiposAplicados = Table.TransformColumnTypes(
        Vista,
        {
            {"id_queja", Int64.Type},
            {"codigo_externo", type text},
            {"fecha", type date},
            {"anio_mes", type text},
            {"formato", type text},
            {"formato_etiqueta", type text},
            {"canal", type text},
            {"producto", type text},
            {"condicion_foto", type text},
            {"procesada", Int64.Type},
            {"idioma", type text},
            {"confianza_idioma", type number},
            {"texto_es", type text},
            {"sentimiento", type text},
            {"etiqueta_sentimiento", type text},
            {"es_negativa", Int64.Type},
            {"score_positivo", type number},
            {"score_neutro", type number},
            {"score_negativo", type number},
            {"tipo_reglas_codigo", type text},
            {"tipo_reglas", type text},
            {"tipo_ia_codigo", type text},
            {"tipo_ia", type text},
            {"metodo_clasificacion", type text},
            {"tiempo_reglas_ms", type number},
            {"tiempo_ia_ms", type number},
            {"tokens_ia", Int64.Type},
            {"tipo_correcto", type text},
            {"en_evaluacion", Int64.Type},
            {"acierto_reglas", Int64.Type},
            {"acierto_ia", Int64.Type}
        }
    )
in
    TiposAplicados
