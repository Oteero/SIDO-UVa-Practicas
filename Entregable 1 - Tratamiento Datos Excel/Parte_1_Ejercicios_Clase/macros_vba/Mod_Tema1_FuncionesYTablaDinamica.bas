Attribute VB_Name = "Mod_Tema1_FuncionesYTablaDinamica"
Option Explicit

' ==============================================================================
' Módulo: Mod_Tema1_FuncionesYTablaDinamica
' Descripción: Completa las fórmulas de las seis hojas del libro
'              Tema_1_Excel_Funciones.xlsx (matemáticas, lógicas, texto, fecha,
'              búsqueda/referencia y tabla dinámica de resumen).
' ==============================================================================
Public Sub ResolverTema1Funciones()
    Dim wb As Workbook
    Dim ws As Worksheet
    Dim wsTD As Worksheet
    Dim wsRes As Worksheet
    Dim lo As ListObject
    Dim pc As PivotCache
    Dim pt As PivotTable
    Dim r As Long

    Set wb = ThisWorkbook
    Application.ScreenUpdating = False

    ' 1. Hoja "Funciones matematicas"
    Set ws = wb.Worksheets("Funciones matematicas")
    ws.Range("B16").Formula = "=SUM(B2:B13)"
    ws.Range("B17").Formula = "=SUMIF(A2:A13,""A"",B2:B13)"
    ws.Range("B18").Formula = "=COUNT(B2:B13)"
    ws.Range("B19").Formula = "=COUNTIF(A2:A13,""A"")"
    ws.Range("B20").Formula = "=AVERAGE(B2:B13)"
    ws.Range("B21").Formula = "=AVERAGEIF(A2:A13,""A"",B2:B13)"
    ws.Range("C17").Value = "Criterio: Categoría A"
    ws.Range("C19").Value = "Criterio: Categoría A"
    ws.Range("C21").Value = "Criterio: Categoría A"

    ' 2. Hoja "Funciones lógicas"
    Set ws = wb.Worksheets("Funciones lógicas")
    For r = 2 To 13
        ws.Cells(r, "D").Formula = "=IF(B" & r & ">C" & r & ",""TRUE"",""FALSE"")"
        ws.Cells(r, "E").Formula = "=IF(AND(B" & r & ">C" & r & ",A" & r & "=""A""),""TRUE"",""FALSE"")"
        ws.Cells(r, "F").Formula = "=IF(OR(B" & r & ">C" & r & ",A" & r & "=""A""),""TRUE"",""FALSE"")"
    Next r

    ' 3. Hoja "Funciones texto " (con espacio final en el nombre de la pestaña)
    Set ws = wb.Worksheets("Funciones texto ")
    For r = 2 To 13
        ws.Cells(r, "B").Formula = "=LEFT(A" & r & ",3)"
        ws.Cells(r, "C").Formula = "=RIGHT(A" & r & ",3)"
        ws.Cells(r, "D").Formula = "=CONCATENATE(B" & r & ",C" & r & ")"
        ws.Cells(r, "E").Formula = "=LEN(A" & r & ")"
    Next r

    ' 4. Hoja "Funciones fecha"
    Set ws = wb.Worksheets("Funciones fecha")
    ws.Range("B16").Formula = "=TODAY()"
    ws.Range("B16").NumberFormat = "dd/mm/yyyy"
    ws.Range("B17").Formula = "=NOW()"
    ws.Range("B17").NumberFormat = "dd/mm/yyyy hh:mm"
    For r = 2 To 13
        ws.Cells(r, "C").Formula = "=YEAR(A" & r & ")"
        ws.Cells(r, "C").NumberFormat = "0"
        ws.Cells(r, "D").Formula = "=MONTH(A" & r & ")"
        ws.Cells(r, "D").NumberFormat = "0"
        ws.Cells(r, "E").Formula = "=DAY(A" & r & ")"
        ws.Cells(r, "E").NumberFormat = "0"
        ws.Cells(r, "F").Formula = "=DAYS($B$16,A" & r & ")"
        ws.Cells(r, "F").NumberFormat = "0"
    Next r

    ' 5. Hoja "Funciones otros"
    Set ws = wb.Worksheets("Funciones otros")
    For r = 2 To 13
        ws.Cells(r, "I").Formula = "=VLOOKUP(H" & r & ",Tabla1,3,FALSE)"
        ws.Cells(r, "J").Formula = "=ROW(H" & r & ")"
        ws.Cells(r, "K").Formula = "=RANK.EQ(I" & r & ",$I$2:$I$13)"
        ws.Cells(r, "L").Formula = "=COLUMN(B" & r & ")"
    Next r

    ' 6. Hoja "Tabla dinámica" -> convertir en tabla y generar resumen en TD_Resumen
    Set wsTD = wb.Worksheets("Tabla dinámica")
    If wsTD.ListObjects.Count = 0 Then
        Set lo = wsTD.ListObjects.Add(xlSrcRange, wsTD.Range("A1:E201"), , xlYes)
        lo.Name = "TablaEjemploTD"
        lo.TableStyle = "TableStyleMedium2"
    Else
        Set lo = wsTD.ListObjects(1)
        lo.Name = "TablaEjemploTD"
    End If

    On Error Resume Next
    Application.DisplayAlerts = False
    wb.Worksheets("TD_Resumen").Delete
    Application.DisplayAlerts = True
    On Error GoTo 0

    Set wsRes = wb.Worksheets.Add(After:=wsTD)
    wsRes.Name = "TD_Resumen"

    Set pc = wb.PivotCaches.Create(SourceType:=xlDatabase, SourceData:=lo.Range)
    Set pt = pc.CreatePivotTable(TableDestination:=wsRes.Range("A3"), TableName:="TD_Ventas_Ejemplo")
    With pt
        .PivotFields("Vendedor").Orientation = xlRowField
        .PivotFields("Vendedor").Position = 1
        .PivotFields("Producto").Orientation = xlColumnField
        .PivotFields("Producto").Position = 1
        .PivotFields("Mes").Orientation = xlPageField
        .PivotFields("Mes").Position = 1
        With .AddDataField(.PivotFields("Precio"), "Suma de Precio", xlSum)
            .NumberFormat = "#,##0.00"
        End With
    End With

    wsRes.Columns("A:I").AutoFit
    Application.ScreenUpdating = True
    MsgBox "Tema 1 de funciones y tabla dinámica resuelto correctamente.", vbInformation
End Sub
