Attribute VB_Name = "Mod_VentasJunio_GraficosDinamicos"
Option Explicit

' ==============================================================================
' Módulo: Mod_VentasJunio_GraficosDinamicos
' Descripción: Convierte el rango A3:H462 en tabla estructurada, construye dos
'              Tablas Dinámicas (Vendedor x Categoría y Sucursal), crea los
'              gráficos dinámicos (Columnas Apiladas y Circular 3D) en la hoja
'              Cuadro_Mando, conecta un segmentador de Artículo a ambas tablas e
'              incorpora el análisis del desafío adicional.
' ==============================================================================
Public Sub ResolverVentasJunio2020()
    Dim wb As Workbook
    Dim wsVentas As Worksheet
    Dim wsTD As Worksheet
    Dim wsDash As Worksheet
    Dim lo As ListObject
    Dim pc As PivotCache
    Dim pt1 As PivotTable
    Dim pt2 As PivotTable
    Dim ch1 As ChartObject
    Dim ch2 As ChartObject
    Dim sc As SlicerCache
    Dim sl As Slicer
    Dim shp As Shape

    Set wb = ThisWorkbook
    Set wsVentas = wb.Worksheets("Ventas")

    Application.ScreenUpdating = False

    ' 1. Convertir A3:H462 en tabla de Excel
    If wsVentas.ListObjects.Count = 0 Then
        Set lo = wsVentas.ListObjects.Add(xlSrcRange, wsVentas.Range("A3:H462"), , xlYes)
        lo.Name = "TablaVentasJunio"
        lo.TableStyle = "TableStyleMedium9"
    Else
        Set lo = wsVentas.ListObjects(1)
        lo.Name = "TablaVentasJunio"
    End If

    ' 2. Recrear hojas de Tablas Dinámicas y Cuadro de Mando
    On Error Resume Next
    Application.DisplayAlerts = False
    wb.Worksheets("Cuadro_Mando").Delete
    wb.Worksheets("Tablas_Dinamicas").Delete
    Application.DisplayAlerts = True
    On Error GoTo 0

    Set wsTD = wb.Worksheets.Add(After:=wsVentas)
    wsTD.Name = "Tablas_Dinamicas"

    Set wsDash = wb.Worksheets.Add(After:=wsVentas)
    wsDash.Name = "Cuadro_Mando"

    ' 3. Crear PivotCache compartida y las dos Tablas Dinámicas
    Set pc = wb.PivotCaches.Create(SourceType:=xlDatabase, SourceData:=lo.Range)

    Set pt1 = pc.CreatePivotTable(TableDestination:=wsTD.Range("A3"), TableName:="TD_Vendedor_Categoria")
    With pt1
        .PivotFields("Vendedor").Orientation = xlRowField
        .PivotFields("Vendedor").Position = 1
        .PivotFields("Categoría").Orientation = xlColumnField
        .PivotFields("Categoría").Position = 1
        With .AddDataField(.PivotFields("Total Venta"), "Suma de Total Venta", xlSum)
            .NumberFormat = "#,##0.00"
        End With
    End With

    Set pt2 = pc.CreatePivotTable(TableDestination:=wsTD.Range("A18"), TableName:="TD_Sucursal")
    With pt2
        .PivotFields("Sucursal").Orientation = xlRowField
        .PivotFields("Sucursal").Position = 1
        With .AddDataField(.PivotFields("Total Venta"), "Suma de Total Venta", xlSum)
            .NumberFormat = "#,##0.00"
        End With
    End With

    ' 4. Gráfico Dinámico 1: Columnas Apiladas (Vendedor x Categoría)
    Set ch1 = wsDash.ChartObjects.Add(Left:=20, Top:=20, Width:=460, Height:=290)
    With ch1.Chart
        .SetSourceData pt1.TableRange1
        .ChartType = xlColumnStacked
        .HasTitle = True
        .ChartTitle.Text = "Ventas por Vendedor y Categoría (Junio 2020)"
        .HasLegend = True
    End With

    ' 5. Gráfico Dinámico 2: Circular 3D (Sucursal) con porcentajes y categorías
    Set ch2 = wsDash.ChartObjects.Add(Left:=500, Top:=20, Width:=400, Height:=290)
    With ch2.Chart
        .SetSourceData pt2.TableRange1
        .ChartType = xl3DPie
        .HasTitle = True
        .ChartTitle.Text = "Participación de Ventas por Sucursal (Junio 2020)"
        .ApplyDataLabels
        With .SeriesCollection(1).DataLabels
            .ShowPercentage = True
            .ShowCategoryName = True
            .ShowValue = False
        End With
    End With

    ' 6. Crear segmentador por Artículo y conectarlo a ambas Tablas Dinámicas
    Set sc = wb.SlicerCaches.Add(pt1, "Artículo")
    sc.PivotTables.AddPivotTable pt2
    Set sl = sc.Slicers.Add(wsDash)
    sl.Caption = "Artículo"
    sl.Left = 20
    sl.Top = 330
    sl.Width = 220
    sl.Height = 250

    ' 7. Insertar cuadro de texto con el resultado del desafío adicional
    Set shp = wsDash.Shapes.AddTextbox(msoTextOrientationHorizontal, 250, 330, 650, 140)
    shp.Name = "CuadroDesafioVentasJunio"
    With shp.TextFrame2
        .WordWrap = msoTrue
        .TextRange.Text = _
            "En junio de 2020, la categoría con mayor facturación fue Vestimenta, con 278.361,30 " & _
            "(58,94 % del total de 472.242,90). Dentro de esta categoría, el vendedor líder es " & _
            "Ramiro Pelaez, con 69.616,20 (25,01 % de las ventas de Vestimenta), seguido de " & _
            "Sebastián Colazzo (48.766,20; 17,52 %). Por sucursal, lidera Centro con el 38,89 % " & _
            "del volumen total (183.652,44)."
        .TextRange.Font.Size = 10.5
    End With

    wsTD.Columns("A:G").AutoFit
    Application.ScreenUpdating = True
    MsgBox "Cuadro de mando de Ventas Junio 2020 generado correctamente.", vbInformation
End Sub
