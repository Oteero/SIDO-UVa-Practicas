"""Convierte tu .env en el JSON para pegar en Azure App Service.

Uso (desde la carpeta crm-azure-alumnos):
    python variables_azure/env_a_appsettings.py paso6_respuesta_ia/.env

Crea variables_azure/mis_appsettings.json con TUS claves.
Ábrelo, copia todo y pégalo en la Web App:
    Configuración > Variables de entorno > Configuración de la aplicación > Edición avanzada
(sustituye todo el contenido del cuadro). Después pulsa Aceptar y Aplicar.

¡Ese fichero contiene tus claves! No lo compartas ni lo subas a Git. Bórralo al terminar.
"""
import json
import sys
from pathlib import Path

if len(sys.argv) != 2:
    sys.exit("Uso: python variables_azure/env_a_appsettings.py <carpeta_del_paso>/.env")

origen = Path(sys.argv[1])
if not origen.is_file():
    sys.exit(f"No encuentro {origen}. ¿Has creado el .env en esa carpeta?")

variables = {"SCM_DO_BUILD_DURING_DEPLOYMENT": "true"}
for linea in origen.read_text(encoding="utf-8").splitlines():
    linea = linea.strip()
    if not linea or linea.startswith("#") or "=" not in linea:
        continue
    nombre, valor = linea.split("=", 1)
    variables[nombre.strip()] = valor.strip().strip('"').strip("'")

variables["MODO_SIMULADO"] = "0"
vacias = [nombre for nombre, valor in variables.items() if not valor]

destino = Path(__file__).with_name("mis_appsettings.json")
destino.write_text(json.dumps(
    [{"name": n, "value": v, "slotSetting": False} for n, v in variables.items()],
    indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
destino.chmod(0o600)

print(f"Creado {destino} con {len(variables)} variables.")
if vacias:
    print("Atención, estas variables están vacías y ese servicio quedará en modo simulado:")
    for nombre in vacias:
        print(f"  - {nombre}")
print("Recuerda: contiene tus claves. Bórralo cuando lo hayas pegado en Azure.")
