Attribute VB_Name = "Mod_Actualizacion_CuadroMando"
Option Explicit

'==============================================================================
' Módulo: Mod_Actualizacion_CuadroMando
' Objetivo: Refrescar automáticamente la consulta de Power Query (Datos_Olist_Limpios)
'           y todas las Tablas Dinámicas / Gráficos Dinámicos del Cuadro de Mando.
' Nota: Si se incrusta en el libro, guardar como Libro habilitado para macros (.xlsm).
'==============================================================================

Public Sub ActualizarTodoCuadroMando()
    Dim cn As WorkbookConnection
    Dim pc As PivotCache
    Dim ws As Worksheet
    Dim pt As PivotTable

    On Error GoTo ErrHandler
    Application.ScreenUpdating = False
    Application.Calculation = xlCalculationManual

    ' 1. Refrescar conexiones de Power Query en primer plano (sin esperar en 2º plano)
    For Each cn In ThisWorkbook.Connections
        If cn.Type = xlConnectionTypeOLEDB Or cn.Type = xlConnectionTypeMODEL Then
            cn.OLEDBConnection.BackgroundQuery = False
        End If
        cn.Refresh
    Next cn

    ' 2. Refrescar todas las cachés de Tablas Dinámicas
    For Each pc In ThisWorkbook.PivotCaches
        pc.Refresh
    Next pc

    ' 3. Asegurar actualización visual en todas las hojas
    For Each ws In ThisWorkbook.Worksheets
        For Each pt In ws.PivotTables
            pt.Update
        Next pt
    Next ws

    Application.Calculation = xlCalculationAutomatic
    Application.ScreenUpdating = True
    MsgBox "Cuadro de mando y consulta Power Query actualizados correctamente.", _
           vbInformation, "SIDO - Entregable 1 (Parte 2)"
    Exit Sub

ErrHandler:
    Application.Calculation = xlCalculationAutomatic
    Application.ScreenUpdating = True
    MsgBox "Error al actualizar el cuadro de mando: " & Err.Description, _
           vbExclamation, "Error de actualización"
End Sub

Public Sub LimpiarFiltrosCuadroMando()
    ' Restablece todos los segmentadores y escalas de tiempo conectados
    Dim sc As SlicerCache

    On Error Resume Next
    For Each sc In ThisWorkbook.SlicerCaches
        sc.ClearAllFilters
    Next sc
    On Error GoTo 0
End Sub
