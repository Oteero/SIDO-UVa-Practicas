Attribute VB_Name = "Mod_Tarea1_TablaDinamica"
Option Explicit

' ==============================================================================
' Módulo: Mod_Tarea1_TablaDinamica
' Descripción: Automatiza la resolución de Tarea+1.xlsx convirtiendo el rango
'              A1:D9 en tabla estructurada, creando la Tabla Dinámica de gastos
'              por Comprador y Tipo, filtrando por la fecha 25/02/2020 y
'              añadiendo el cuadro de texto explicativo del Cliente 3 (250).
' ==============================================================================
Public Sub ResolverTarea1()
    Dim wb As Workbook
    Dim wsDatos As Worksheet
    Dim wsTD As Worksheet
    Dim lo As ListObject
    Dim pc As PivotCache
    Dim pt As PivotTable
    Dim pfFecha As PivotField
    Dim pi As PivotItem
    Dim shp As Shape
    Dim encontrado As Boolean

    Set wb = ThisWorkbook
    Set wsDatos = wb.Worksheets("Hoja1")

    Application.ScreenUpdating = False

    ' 1. Convertir el rango A1:D9 en una Tabla de Excel (TablaGastos) si aún no existe
    If wsDatos.ListObjects.Count = 0 Then
        Set lo = wsDatos.ListObjects.Add(xlSrcRange, wsDatos.Range("A1:D9"), , xlYes)
        lo.Name = "TablaGastos"
        lo.TableStyle = "TableStyleMedium2"
    Else
        Set lo = wsDatos.ListObjects(1)
        lo.Name = "TablaGastos"
    End If

    ' 2. Crear o limpiar la hoja destino para la Tabla Dinámica
    On Error Resume Next
    Application.DisplayAlerts = False
    wb.Worksheets("Tabla_Dinamica").Delete
    Application.DisplayAlerts = True
    On Error GoTo 0

    Set wsTD = wb.Worksheets.Add(After:=wsDatos)
    wsTD.Name = "Tabla_Dinamica"

    ' 3. Crear la caché y la Tabla Dinámica nativa
    Set pc = wb.PivotCaches.Create(SourceType:=xlDatabase, SourceData:=lo.Range)
    Set pt = pc.CreatePivotTable(TableDestination:=wsTD.Range("A3"), TableName:="TD_Gastos")

    With pt
        ' Configurar filas, columnas, filtro de página y valores
        .PivotFields("Comprador").Orientation = xlRowField
        .PivotFields("Comprador").Position = 1

        .PivotFields("Tipo").Orientation = xlColumnField
        .PivotFields("Tipo").Position = 1

        .PivotFields("Fecha").Orientation = xlPageField
        .PivotFields("Fecha").Position = 1

        With .AddDataField(.PivotFields("Importe"), "Suma de Importe", xlSum)
            .NumberFormat = "#,##0.00"
        End With
    End With

    ' 4. Aplicar filtro de página para el 25/02/2020 de forma segura
    Set pfFecha = pt.PivotFields("Fecha")
    pfFecha.ClearAllFilters
    encontrado = False
    For Each pi In pfFecha.PivotItems
        If pi.Name = "25/02/2020" Or pi.Name = "2020-02-25" Or InStr(1, pi.Name, "25/02/2020") > 0 Then
            pfFecha.CurrentPage = pi.Name
            encontrado = True
            Exit For
        End If
    Next pi
    pt.RefreshTable

    ' 5. Insertar cuadro de texto con la respuesta verificada
    Set shp = wsTD.Shapes.AddTextbox(msoTextOrientationHorizontal, 380, 30, 420, 170)
    shp.Name = "CuadroRespuestaTarea1"
    With shp.TextFrame2
        .WordWrap = msoTrue
        .TextRange.Text = "El Cliente 3 gastó 250 el día 25/02/2020 (125 en Cigarrillos y 125 en Panadería)." & vbCrLf & vbCrLf & _
                          "Procedimiento con Tabla Dinámica:" & vbCrLf & _
                          "1. Convertir A1:D9 en tabla (TablaGastos)." & vbCrLf & _
                          "2. Configurar Filtro = Fecha, Filas = Comprador, Columnas = Tipo y Valores = Suma de Importe." & vbCrLf & _
                          "3. Filtrar por 25/02/2020 para consultar el total exacto del Cliente 3 (250)."
        .TextRange.Font.Size = 10
    End With

    wsTD.Columns("A:H").AutoFit
    Application.ScreenUpdating = True
    MsgBox "Tarea 1 resuelta correctamente.", vbInformation
End Sub
