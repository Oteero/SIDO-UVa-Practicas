Attribute VB_Name = "Mod_Desafio2_ConexionesYProyeccion"
Option Explicit

' ==============================================================================
' Módulo: Mod_Desafio2_ConexionesYProyeccion
' Descripción: Conecta el segmentador de Región y la escala de tiempo de Fecha
'              Operación a todas las Tablas Dinámicas de Hoja1, corrige la
'              proyección 2020 (+7 %) sobre Volumen [tn] mediante campos
'              calculados con fracciones exactas (107/100 y 7/100) e inserta el
'              cuadro de texto con la interpretación y recomendaciones.
' ==============================================================================
Public Sub ResolverDesafio2()
    Dim wb As Workbook
    Dim ws As Worksheet
    Dim ptBase As PivotTable
    Dim ptProy As PivotTable
    Dim sc As SlicerCache
    Dim shp As Shape

    Set wb = ThisWorkbook
    Set ws = wb.Worksheets("Hoja1")
    Set ptBase = ws.PivotTables("Producto")

    Application.ScreenUpdating = False

    ' 1. Eliminar si ya existiera una tabla previa llamada Proyeccion_Volumen_2020
    On Error Resume Next
    ws.PivotTables("Proyeccion_Volumen_2020").TableRange2.Clear
    On Error GoTo 0

    ' 2. Crear nueva Tabla Dinámica en H3 reutilizando la PivotCache de Producto
    Set ptProy = ptBase.PivotCache.CreatePivotTable( _
        TableDestination:=ws.Range("H3"), _
        TableName:="Proyeccion_Volumen_2020")

    With ptProy
        .PivotFields("Producto").Orientation = xlRowField
        .PivotFields("Producto").Position = 1

        ' Añadir campos calculados en Volumen [tn] usando fracciones exactas
        ' para evitar conflictos de separador decimal entre configuraciones regionales
        On Error Resume Next
        .CalculatedFields.Add "Proyeccion_2020_Tn", "='Volumen [tn]'*107/100", True
        .CalculatedFields.Add "Incremento_2020_Tn", "='Volumen [tn]'*7/100", True
        On Error GoTo 0

        With .AddDataField(.PivotFields("Volumen [tn]"), "Ventas 2019 (Tn)", xlSum)
            .NumberFormat = "#,##0.00"
        End With
        With .AddDataField(.PivotFields("Proyeccion_2020_Tn"), "Proyección 2020 (Tn)", xlSum)
            .NumberFormat = "#,##0.00"
        End With
        With .AddDataField(.PivotFields("Incremento_2020_Tn"), "Incremento previsto (Tn)", xlSum)
            .NumberFormat = "#,##0.00"
        End With
    End With

    ' 3. Conectar el segmentador de Región y la escala de tiempo a todas las tablas dinámicas
    For Each sc In wb.SlicerCaches
        If sc.Name = "SegmentaciónDeDatos_Región" Or sc.Name = "NativeTimeline_Fecha_Operación" Then
            On Error Resume Next
            sc.PivotTables.AddPivotTable ws.PivotTables("Producto")
            sc.PivotTables.AddPivotTable ws.PivotTables("Cliente")
            sc.PivotTables.AddPivotTable ws.PivotTables("TablaDinámica14")
            sc.PivotTables.AddPivotTable ws.PivotTables("TablaDinámica15")
            sc.PivotTables.AddPivotTable ptProy
            On Error GoTo 0
        End If
    Next sc

    ' 4. Añadir cuadro de texto en zona libre (columnas H:L, filas 16:38)
    On Error Resume Next
    ws.Shapes("CuadroAnalisisDesafio2").Delete
    On Error GoTo 0

    Set shp = ws.Shapes.AddTextbox(msoTextOrientationHorizontal, _
        ws.Range("H16").Left, ws.Range("H16").Top, 480, 310)
    shp.Name = "CuadroAnalisisDesafio2"
    With shp.TextFrame2
        .WordWrap = msoTrue
        .TextRange.Text = _
            "INTERPRETACIÓN DE RESULTADOS (2019 y proyección 2020 +7 %)" & vbCrLf & _
            "• Total 2019: 1.857,38 tn (368.565,88 $). Proyección 2020 (+7 %): 1.987,40 tn (+130,02 tn)." & vbCrLf & _
            "• Productos: KMAX-021 (18,96 %), NAZOE-009 (17,80 %) y PSOIL-017 (12,92 %) concentran el 49,69 % del volumen." & vbCrLf & _
            "• Mercados y clientes: Sur (38,62 %) y Centro-Oeste (35,57 %) suman el 74,19 %. Vedafuto SC S.L., Huwigupa S.A. y Lakuleqo S.A. lideran la cartera (top 5 = 47,51 % del volumen)." & vbCrLf & _
            "• Estacionalidad: pico en agosto (220,44 tn) y valle en junio (47,69 tn)." & vbCrLf & vbCrLf & _
            "RECOMENDACIONES PARA PRODUCCIÓN" & vbCrLf & _
            "• Ampliar la capacidad un +7 % (+130,02 tn) priorizando la línea granulada líder: KMAX-021 (+24,65 tn), NAZOE-009 (+23,15 tn) y PSOIL-017 (+16,80 tn)." & vbCrLf & _
            "• Acumular inventario previo al repunte de julio-agosto y programar mantenimientos en el valle de junio." & vbCrLf & vbCrLf & _
            "RECOMENDACIONES PARA MARKETING" & vbCrLf & _
            "• Consolidar acuerdos de volumen y fidelización en Sur, Centro-Oeste y clientes clave." & vbCrLf & _
            "• Impulsar la captación en Nordeste (solo 3,49 % del volumen) y clientes menores para reducir la dependencia del top 5."
        .TextRange.Font.Size = 9.5
    End With

    wb.RefreshAll
    ws.Columns("H:K").AutoFit
    Application.ScreenUpdating = True
    MsgBox "Desafío 2 actualizado correctamente.", vbInformation
End Sub
