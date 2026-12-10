# Prácticas SIDO — Universidad de Valladolid (2026–2027)

![UVa](https://img.shields.io/badge/Universidad%20de%20Valladolid-SIDO%202026--2027-7A1C1C?style=flat-square)
![Excel](https://img.shields.io/badge/Excel-Power%20Query%20%26%20VBA-217346?style=flat-square&logo=microsoftexcel&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-DAX%20%26%20Star%20Schema-F2C811?style=flat-square&logo=powerbi&logoColor=black)
![Azure AI](https://img.shields.io/badge/Microsoft%20Azure-SQL%20%7C%20AI%20%7C%20OpenAI-0078D4?style=flat-square&logo=microsoftazure&logoColor=white)
![Python](https://img.shields.io/badge/Python-Flask%20%26%20Chart.js-3776AB?style=flat-square&logo=python&logoColor=white)

Repositorio de prácticas de la asignatura **Sistemas de Información y Dirección de Organizaciones (SIDO)**, 4.º curso del **Grado en Ingeniería Informática** (Universidad de Valladolid).

**Autor:** Sergio Otero García (`sergio.otero.garcia@estudiantes.uva.es`)

---

## Recorrido de la asignatura

```mermaid
flowchart LR
    E1["Entregable 1<br/>Excel · Power Query · VBA<br/>ETL y Cuadro de Mando"]
    E2["Entregable 2<br/>Power BI Desktop<br/>Modelo Estrella · DAX · Mapas"]
    E3["Entregable 3<br/>Microsoft Azure & IA<br/>SQL · OCR · NLP · OpenAI · Web App"]

    E1 --> E2 --> E3
```

---

## Resumen de entregables

| Entregable | Tecnologías principales | Contenido destacado | Acceso |
| :--- | :--- | :--- | :--- |
| **1. Tratamiento de datos en Excel** | Excel, Power Query (M), Power Pivot, VBA | 5 libros resueltos de clase, macros `.bas`, ETL y cuadro de mando sobre Olist + presentación | [Ver detalle](Entregable%201%20-%20Tratamiento%20Datos%20Excel/README.md) |
| **2. ETL y Cuadro de Mando en Power BI** | Power BI Desktop (`.pbix`/`.pbip`), M, DAX | 4 prácticas de clase (incl. mapas FRUTACOR SA) + modelo en estrella Olist (110k líneas) y presentación | [Ver detalle](Entregable%202%20-%20Power%20BI/README.md) |
| **3. Servicios de IA y Cloud en Azure** | Python, Flask, Azure SQL, Blob, Vision OCR, Translator, Language, OpenAI, Chart.js | CRM analítico de 150 quejas multilingües desplegado en App Service + taller Flask ampliado | [Ver detalle](Entregable%203%20-%20Azure%20IA/README.md) |

> [!TIP]
> La aplicación web del **Entregable 3** está desplegada en **Azure App Service**: [https://app-crm-uva-sog26.azurewebsites.net/](https://app-crm-uva-sog26.azurewebsites.net/)

---

## Vista previa (Cuadro de Mando Olist — Power BI)

| Visión ejecutiva y ventas (BRL) | Logística, entregas y satisfacción |
| :---: | :---: |
| ![Página 1 Power BI](Entregable%202%20-%20Power%20BI/Parte_2_Cuadro_Mando_Olist/capturas/olist_pagina1.png) | ![Página 2 Power BI](Entregable%202%20-%20Power%20BI/Parte_2_Cuadro_Mando_Olist/capturas/olist_pagina2.png) |

---

## Estructura del repositorio

```text
SIDO-UVa-Practicas/
├── Entregable 1 - Tratamiento Datos Excel/
│   ├── Parte_1_Ejercicios_Clase/        # 5 libros Excel, macros VBA y capturas
│   ├── Parte_2_Cuadro_Mando_Olist/      # Cuadro de mando Olist, código M, macro y presentación
│   └── README.md
├── Entregable 2 - Power BI/
│   ├── Parte_1_Ejercicios_Clase/        # 4 informes (.pbix/.pbip), códigos M y memorias PDF
│   ├── Parte_2_Cuadro_Mando_Olist/      # Modelo estrella Olist (.pbix/.pbip), tema JSON y presentación
│   └── README.md
└── Entregable 3 - Azure IA/
    ├── Entregable3_Quejas_Azure/        # CRM analítico de quejas en Azure + memoria LaTeX/PDF
    ├── crm-azure-alumnos/               # Versión final del taller (paso6_respuesta_ia)
    ├── evidencias/                      # Comparativa de prompts y expediente JSON de ejemplo
    └── README.md
```

---

## Datos externos y exclusiones

> [!NOTE]
> Para mantener el repositorio ligero y seguro, en `.gitignore` se excluyen los CSV crudos de Olist (> 50 MB), las tablas CSV intermedias regenerables, los paquetes `.zip` de entrega, los entornos virtuales (`.venv/`) y todos los archivos `.env` con credenciales de Azure.

- **Dataset principal (Entregables 1, 2 y 3):** *Brazilian E-Commerce Public Dataset by Olist* — disponible en [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
