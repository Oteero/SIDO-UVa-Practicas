import argparse
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import config
from procesar import procesar_lote
from servicios import correo


def main():
    parser = argparse.ArgumentParser(description="Ingesta automática de correos (.eml o IMAP SSL)")
    parser.add_argument(
        "--carpeta",
        default=str(config.BASE / "datos" / "correos_eml"),
        help="Carpeta local con archivos .eml de entrada",
    )
    parser.add_argument("--imap", action="store_true", help="Leer buzón IMAP SSL configurado en .env")
    parser.add_argument("--procesar", action="store_true", help="Ejecutar pipeline cognitivo sobre las nuevas")
    parser.add_argument("--sin-ia", action="store_true", help="Omitir Azure OpenAI al procesar el lote")
    args = parser.parse_args()

    if args.imap:
        resumen_ingesta = correo.importar_imap(procesar_ahora=False)
    else:
        resumen_ingesta = correo.importar_carpeta_eml(Path(args.carpeta), procesar_ahora=False)

    print(f"Ingesta de correo -> {resumen_ingesta}")
    if args.procesar:
        resumen_lote = procesar_lote(con_ia=not args.sin_ia)
        print(f"Procesamiento posterior -> {resumen_lote}")


if __name__ == "__main__":
    main()
