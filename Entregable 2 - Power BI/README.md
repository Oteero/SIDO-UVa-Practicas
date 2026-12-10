# Entregable 2 — ETL y cuadro de mando en Power BI

![Power BI](https://img.shields.io/badge/Power%20BI-Desktop-F2C811?style=flat-square&logo=powerbi&logoColor=black)
![DAX](https://img.shields.io/badge/DAX-Medidas%20y%20YoY-E8A317?style=flat-square)
![Power Query](https://img.shields.io/badge/Power%20Query-Lenguaje%20M-107C41?style=flat-square)
![Modelado](https://img.shields.io/badge/Modelado-Esquema%20en%20Estrella-1F4E79?style=flat-square)

Segunda práctica de la asignatura, dividida en cuatro ejercicios progresivos de clase (Power Query, modelado, medidas DAX y mapas geográficos) y un **cuadro de mando completo en Power BI** sobre el dataset de **Olist E-Commerce** con arquitectura en estrella.

---

## Parte 1 — Prácticas de clase (`Parte_1_Ejercicios_Clase/`)

Cada práctica se incluye tanto en formato binario `.pbix` como en formato de proyecto `.pbip` (legible como JSON/M en GitHub), junto con sus consultas Power Query (`codigo_power_query/`) y memorias en PDF:

| Práctica | Dataset / Caso | Qué se ha hecho | Resultados clave |
| :--- | :--- | :--- | :--- |
| **`PowerBI_Inicio`** | `Operaciones+Inmobiliarias.csv` (USD) | Limpieza de 33 duplicados sobre 168 registros, tipado y resumen por operación | **135** operaciones únicas: 80 ventas (`31,61 M USD`) y 55 alquileres (`145,8k USD`) |
| **`Practica_Introduccion_PowerBI`** | Ventas abr–sep 2024 (`€`) | Modelo analítico, segmentación temporal/categoría y memoria de respuestas ([PDF](Parte_1_Ejercicios_Clase/Practica_Introduccion_PowerBI_Respuestas.pdf)) | **144** ventas; pico en mayo (`427` uds / `211.040 €`); auriculares en julio `13,16 %` |
| **`PowerQuery_y_Mapas`** | `Población.csv` + `.xlsx` (Argentina) | Unión de fuentes en Power Query y visualización cartográfica por provincia | **23** provincias (`30.107.589 hab.`), documentando la anomalía de Río Negro |
| **`Practica_MAPA_PowerBI`** | FRUTACOR SA (`Ventas.csv` + auxiliares) | Modelo estrella, corrección de encabezados, tema corporativo rojo (`tema_rojo_frutacor.json`) y memoria ([PDF](Parte_1_Ejercicios_Clase/Practica_MAPA_PowerBI_Respuestas.pdf)) | **20.243.490** unidades; Córdoba líder (`32,14 %`), `MF001` top producto y dic. 2023 pico |

### Capturas de prácticas de clase

| Análisis comercial (Introducción Power BI) | Mapa geográfico y tema rojo (FRUTACOR SA) |
| :---: | :---: |
| ![Introducción Power BI](Parte_1_Ejercicios_Clase/capturas/intro_general.png) | ![Mapa FRUTACOR](Parte_1_Ejercicios_Clase/capturas/frutacor_mapa.png) |

---

## Parte 2 — Cuadro de mando Olist E-Commerce (`Parte_2_Cuadro_Mando_Olist/`)

### Arquitectura del modelo en estrella

El informe (`Entregable2_Olist_PowerBI.pbix` y proyecto `.pbip`) integra 9 tablas originales de Olist en un **esquema en estrella** con integridad referencial del 100 % y relaciones `1:*` unidireccionales:

```mermaid
erDiagram
    DIM_CALENDARIO ||--o{ FACT_VENTAS : "fecha (791 días)"
    DIM_PRODUCTOS ||--o{ FACT_VENTAS : "producto (32.951)"
    DIM_CLIENTES ||--o{ FACT_VENTAS : "cliente (99.441)"
    DIM_VENDEDORES ||--o{ FACT_VENTAS : "vendedor (3.095)"
    FACT_VENTAS {
        string order_id "96.356 pedidos"
        int line_count "110.071 líneas"
        decimal price_brl "12,90 M BRL"
        decimal freight_brl "2,19 M BRL"
        int review_score "4,08 media"
    }
```

### Indicadores clave obtenidos (moneda `BRL` / `R$`)

| KPI | Valor | Detalle |
| :--- | :---: | :--- |
| **GMV Total** | **`15.086.065,68 BRL`** | `12.897.781,95 BRL` producto + `2.188.283,73 BRL` envío |
| **Ticket Medio por Pedido** | **`156,57 BRL`** | Sobre `96.356` pedidos entregados (`110.071` líneas) |
| **Crecimiento YoY (ene–ago)** | **`+145,80 %`** | Comparativa 2018 frente a 2017 |
| **Entregas a tiempo** | **`93,41 %`** | Media de `12,41` días de entrega (`6,59 %` con retraso) |
| **Valoración media** | **`4,08 ★`** | `4,21 ★` a tiempo vs. `2,26 ★` con retraso (**`-1,95 ★`** de penalización) |

### Vistas del cuadro de mando

#### Página 1 — Visión ejecutiva, evolución de ventas y categorías
![Olist Página 1](Parte_2_Cuadro_Mando_Olist/capturas/olist_pagina1.png)

#### Página 2 — Logística, mapa de entregas y satisfacción del cliente
![Olist Página 2](Parte_2_Cuadro_Mando_Olist/capturas/olist_pagina2.png)

### Archivos principales

- `Entregable2_Olist_PowerBI.pbix` y `pbip/Entregable2_Olist_PowerBI/`: informe completo y código fuente del modelo.
- `Presentacion_Entregable2.pptx`: presentación ejecutiva de 10 diapositivas con las capturas y conclusiones.
- `codigo_power_query/consulta_etl_e2.m`: consultas de transformación en lenguaje M.
- `datos_y_temas/tema_olist_corporativo.json`: tema corporativo personalizado (`Segoe UI`).
- `Entregable2_ETL_PowerBI_UVa.pdf`: enunciado de la práctica.

> [!NOTE]
> Los CSV crudos de Olist y las tablas CSV exportadas del modelo estrella no se suben a Git por peso; el dataset original está disponible en [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
