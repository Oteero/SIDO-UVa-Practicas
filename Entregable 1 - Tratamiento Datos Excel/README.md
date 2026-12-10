# Entregable 1 — Tratamiento de datos y cuadro de mando en Excel

![Excel](https://img.shields.io/badge/Microsoft%20Excel-Tablas%20Dinámicas-217346?style=flat-square&logo=microsoftexcel&logoColor=white)
![Power Query](https://img.shields.io/badge/Power%20Query-Lenguaje%20M-107C41?style=flat-square)
![Power Pivot](https://img.shields.io/badge/Power%20Pivot-Modelo%20de%20Datos-185C37?style=flat-square)
![VBA](https://img.shields.io/badge/Macros-VBA-0F4C81?style=flat-square)

Primera práctica de la asignatura, centrada en el dominio de **Excel avanzado**, automatización mediante **macros VBA**, transformación de datos con **Power Query (M)**, modelado en **Power Pivot** y diseño de un **cuadro de mando ejecutivo** sobre el dataset de **Olist E-Commerce**.

---

## Parte 1 — Ejercicios de clase (`Parte_1_Ejercicios_Clase/`)

Resolución completa de los cinco libros propuestos en clase, junto con sus módulos VBA exportados en `macros_vba/`:

| Libro Excel | Técnicas aplicadas | Macro VBA asociada |
| :--- | :--- | :--- |
| `Tema_1_Excel_Funciones_Resuelto.xlsx` | Funciones de búsqueda, lógicas, agregación condicional y tabla dinámica resumen | `Mod_Tema1_FuncionesYTablaDinamica.bas` |
| `Tarea_1_Resuelto.xlsx` | Limpieza tabular, tablas dinámicas y segmentación de datos | `Mod_Tarea1_TablaDinamica.bas` |
| `Tablas_Desafio_2_Resuelto.xlsx` | Conexiones entre tablas, segmentadores y proyección de resultados | `Mod_Desafio2_ConexionesYProyeccion.bas` |
| `Ventas_Junio_2020_Resuelto.xlsx` | Carga con Power Query, actualización automática y gráficos dinámicos | `Mod_VentasJunio_GraficosDinamicos.bas` · `Mod_Actualizacion_Automatica.bas` |
| `Tablas_Desafio_4_Resuelto.xlsx` | Modelo relacional en Power Pivot, relaciones `1:*` y tabla/gráfico dinámico | — |

### Capturas destacadas

| Tabla dinámica (Tarea 1) | Modelo de datos (Desafío 4) | Tabla dinámica y gráfico (Desafío 4) |
| :---: | :---: | :---: |
| ![Tarea 1](Parte_1_Ejercicios_Clase/capturas/01_Tarea1_TablaDinamica.png) | ![Modelo Desafío 4](Parte_1_Ejercicios_Clase/capturas/02_Desafio4_Relacion_ModeloDatos.png) | ![Gráfico Desafío 4](Parte_1_Ejercicios_Clase/capturas/03_Desafio4_TablaDinamica_y_Grafico.png) |

---

## Parte 2 — Cuadro de mando Olist E-Commerce (`Parte_2_Cuadro_Mando_Olist/`)

Flujo completo de **ETL y análisis de negocio** sobre los pedidos reales de Olist (Brasil):

```mermaid
flowchart LR
    CSV["CSVs crudos Olist<br/>(Kaggle)"] --> PQ["Power Query (M)<br/>Datos_Olist_Limpios.m"]
    PQ --> XLSX["Cuadro de Mando Excel<br/>Tablas dinámicas + KPIs + Segmentadores"]
    VBA["Macro VBA<br/>Actualización automática"] -.-> XLSX
    XLSX --> PPTX["Presentación ejecutiva<br/>Presentacion_Entregable1_Olist.pptx"]
```

### Archivos incluidos

- **`Entregable1_Parte2_Olist_CuadroMando.xlsx`**: libro principal con la hoja de datos limpios, tablas dinámicas auxiliares y cuadro de mando interactivo con segmentadores de tiempo, estado y categoría.
- **`codigo_power_query/Datos_Olist_Limpios.m`**: script en lenguaje M con la limpieza de nulos, tipado de fechas/importes, cruce de tablas y columnas calculadas.
- **`macros_vba/Mod_Actualizacion_CuadroMando.bas`**: macro VBA para refrescar conexiones y tablas dinámicas en un clic.
- **`Presentacion_Entregable1_Olist.pptx`**: presentación con el resumen del proceso ETL y conclusiones de negocio.
- **`Entregable1_ETL_Cuadro_Mando_estilo_UVa.pdf`**: enunciado de la práctica.

> [!NOTE]
> Para refrescar las consultas de Power Query en otro equipo, descarga el dataset de [Olist en Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) y ajusta la ruta base en `Datos_Olist_Limpios.m`.
