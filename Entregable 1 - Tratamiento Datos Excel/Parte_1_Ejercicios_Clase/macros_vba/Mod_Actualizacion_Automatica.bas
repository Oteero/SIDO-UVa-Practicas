Attribute VB_Name = "Mod_Actualizacion_Automatica"
Option Explicit

' ==============================================================================
' Módulo: Mod_Actualizacion_Automatica
' Descripción: Versión documentada de la macro de actualización automática
'              basada en Codigo_Actualizacion_Automatica.txt.
'
' NOTA IMPORTANTE DE IMPLEMENTACIÓN EN EXCEL:
'   1. El procedimiento de evento Worksheet_Change DEBE ubicarse en el módulo
'      de código de la hoja correspondiente (por ejemplo, Hoja1 o Ventas),
'      NO en un módulo estándar, para que Excel lo dispare automáticamente
'      cuando cambie cualquier celda de esa hoja.
'   2. Si se incrusta código VBA dentro del libro de trabajo, este debe
'      guardarse con extensión habilitada para macros (.xlsm).
'   3. Se incluye protección frente a bucles recursivos (EnableEvents = False)
'      y un procedimiento auxiliar público para ejecutar la actualización manual.
' ==============================================================================

' --- Código para pegar en el módulo de la hoja (p. ej. Hoja1 (Datos)) ---
Private Sub Worksheet_Change(ByVal Target As Range)
    On Error GoTo RestaurarEventos

    ' Desactivar eventos temporalmente para evitar reentradas durante RefreshAll
    Application.EnableEvents = False
    ThisWorkbook.RefreshAll

RestaurarEventos:
    Application.EnableEvents = True
End Sub

' --- Procedimiento auxiliar invocable desde botón o módulo estándar ---
Public Sub ActualizarTodoElLibro()
    Application.ScreenUpdating = False
    ThisWorkbook.RefreshAll
    Application.ScreenUpdating = True
End Sub
