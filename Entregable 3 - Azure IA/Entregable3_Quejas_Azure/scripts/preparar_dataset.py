import csv
from pathlib import Path
import random
import re
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import config
from servicios import traductor

RUTA_OLIST = Path(
    r"C:\Users\0teero\OneDrive - UVa\Documentos\Uni\4º Cuarto\1º Cuatri\SIDO\Prácticas\Datasets\Olist_ECommerce"
)

CANALES = ("Web corporativa", "Correo electrónico", "App móvil", "Carta postal", "Formulario soporte")

PATRONES_PT = {
    "facturacion": ("cobrado", "cobranca", "reembolso", "estorno", "boleto", "cartao", "fatura", "nota fiscal", "dinheiro", "pagar", "paguei", "valor"),
    "atencion_recibida": ("atendimento", "sac", "resposta", "responder", "contato", "telefone", "chat", "email", "cancelar", "cancelamento", "mal atendido", "educado"),
    "problema_tecnico": ("funciona", "funcionando", "defeito tecnico", "carrega", "bateria", "tela", "ligar", "liga", "aplicativo", "site", "sistema", "erro", "travando", "queimou"),
    "producto_defectuoso": ("quebrado", "danificado", "defeito", "errado", "diferente", "falso", "falsificado", "riscado", "amassado", "incompleto", "faltando", "qualidade", "usado", "rasgado", "sujo"),
    "entrega": ("entrega", "entregue", "chegou", "atraso", "atrasado", "prazo", "correios", "transportadora", "pacote", "frete", "extraviado", "demora", "demorou", "nao recebi"),
}

FUENTES = {
    "limpia": (r"C:\Windows\Fonts\Inkfree.ttf", 30),
    "cuadriculada": (r"C:\Windows\Fonts\mvboli.ttf", 28),
    "arrugada_sombra": (r"C:\Windows\Fonts\Inkfree.ttf", 29),
    "luz_baja": (r"C:\Windows\Fonts\Inkfree.ttf", 27),
    "cursiva_dificil": (r"C:\Windows\Fonts\FREESCPT.TTF", 36),
    "desenfoque": (r"C:\Windows\Fonts\cour.ttf", 25),
}


def anonimizar(texto):
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[correo]", texto)
    t = re.sub(r"https?://\S+|www\.\S+", "[enlace]", t)
    t = re.sub(r"\b\d{6,}\b", "[referencia]", t)
    t = re.sub(r"\b(eu|yo|I|je),\s+[A-ZÁÉÍÓÚ][a-záéíóú]+(?:\s+[A-ZÁÉÍÓÚ][a-záéíóú]+){1,3},?", r"\1, [cliente],", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def clasificar_semilla_pt(texto):
    low = texto.lower()
    reemplazos = str.maketrans("áàãâéêíóôõúç", "aaaaeeiooouc")
    norm = low.translate(reemplazos)
    mejor_tipo, mejor_score = "otros", 0
    for tipo, kws in PATRONES_PT.items():
        sc = sum(1 for kw in kws if kw in norm)
        if sc > mejor_score:
            mejor_score = sc
            mejor_tipo = tipo
    return mejor_tipo


def cargar_categorias_olist():
    trad_cat = {}
    f_trad = RUTA_OLIST / "product_category_name_translation.csv"
    if f_trad.is_file():
        with f_trad.open("r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                trad_cat[r["product_category_name"]] = r["product_category_name_english"]

    prod_cat = {}
    f_prod = RUTA_OLIST / "olist_products_dataset.csv"
    if f_prod.is_file():
        with f_prod.open("r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                c = r.get("product_category_name") or ""
                prod_cat[r["product_id"]] = trad_cat.get(c, c) or "general"

    order_cat = {}
    f_items = RUTA_OLIST / "olist_order_items_dataset.csv"
    if f_items.is_file():
        with f_items.open("r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                oid = r["order_id"]
                if oid not in order_cat:
                    order_cat[oid] = prod_cat.get(r["product_id"], "general")
    return order_cat


def envolver_texto(draw, texto, font, max_width):
    palabras = texto.split()
    lineas = []
    actual = []
    for p in palabras:
        prueba = " ".join(actual + [p])
        bbox = draw.textbbox((0, 0), prueba, font=font)
        if bbox[2] - bbox[0] <= max_width or not actual:
            actual.append(p)
        else:
            lineas.append(" ".join(actual))
            actual = [p]
    if actual:
        lineas.append(" ".join(actual))
    return lineas


def renderizar_foto(texto, condicion, destino, seed):
    rng = random.Random(seed)
    w, h = 980, 560
    font_path, font_size = FUENTES[condicion]
    try:
        font = ImageFont.truetype(font_path, font_size)
    except OSError:
        font = ImageFont.load_default()

    if condicion == "luz_baja":
        bg = (84, 82, 78)
        ink = (48, 46, 44)
    elif condicion == "arrugada_sombra":
        bg = (232, 224, 208)
        ink = (30, 34, 48)
    elif condicion == "cuadriculada":
        bg = (248, 250, 252)
        ink = (22, 48, 122)
    else:
        bg = (247, 246, 242)
        ink = (25, 28, 35)

    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)

    if condicion == "cuadriculada":
        for x in range(0, w, 32):
            draw.line([(x, 0), (x, h)], fill=(214, 228, 242), width=1)
        for y in range(0, h, 32):
            draw.line([(0, y), (w, y)], fill=(214, 228, 242), width=1)
        draw.line([(92, 0), (92, h)], fill=(228, 165, 165), width=2)

    if condicion == "arrugada_sombra":
        for y in range(h):
            sombra = int(42 * (y / h))
            color = (max(140, bg[0] - sombra), max(135, bg[1] - sombra), max(120, bg[2] - sombra))
            draw.line([(0, y), (w, y)], fill=color, width=1)
        for _ in range(7):
            x1, y1 = rng.randint(0, w), rng.randint(0, h)
            x2, y2 = x1 + rng.randint(-260, 260), y1 + rng.randint(-180, 180)
            draw.line([(x1, y1), (x2, y2)], fill=(196, 188, 174), width=2)

    margen_x = 110 if condicion == "cuadriculada" else 64
    lineas = envolver_texto(draw, texto, font, w - margen_x - 64)
    y = 66
    espaciado = 40 if condicion == "cursiva_dificil" else 48
    for linea in lineas[:9]:
        jitter_x = rng.randint(-3, 4) if condicion != "limpia" else 0
        jitter_y = rng.randint(-2, 2) if condicion != "limpia" else 0
        draw.text((margen_x + jitter_x, y + jitter_y), linea, fill=ink, font=font)
        y += espaciado

    if condicion in ("arrugada_sombra", "cursiva_dificil"):
        angulo = rng.uniform(-2.3, 2.3)
        img = img.rotate(angulo, resample=Image.BICUBIC, expand=False, fillcolor=bg)

    if condicion == "desenfoque":
        img = img.filter(ImageFilter.GaussianBlur(radius=1.65))

    destino.parent.mkdir(parents=True, exist_ok=True)
    calidad = 62 if condicion in ("luz_baja", "desenfoque") else 82
    img.save(destino, format="JPEG", quality=calidad)


def preparar():
    rng = random.Random(202612)
    order_cat = cargar_categorias_olist()
    f_reviews = RUTA_OLIST / "olist_order_reviews_dataset.csv"

    cubos = {
        "entrega": [],
        "producto_defectuoso": [],
        "facturacion": [],
        "atencion_recibida": [],
        "problema_tecnico": [],
        "otros": [],
    }
    vistos = set()

    with f_reviews.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("review_score") not in ("1", "2"):
                continue
            msg = anonimizar(r.get("review_comment_message") or "")
            if len(msg) < 55 or len(msg) > 220:
                continue
            if msg.lower() in vistos:
                continue
            fecha = (r.get("review_creation_date") or "")[:10]
            if not fecha.startswith(("2017-", "2018-")):
                continue
            vistos.add(msg.lower())
            tipo_sem = clasificar_semilla_pt(msg)
            cubos[tipo_sem].append(
                {
                    "review_id": r["review_id"],
                    "texto_pt": msg,
                    "fecha": fecha,
                    "producto": order_cat.get(r["order_id"], "general"),
                    "tipo_semilla": tipo_sem,
                }
            )

    # Selección equilibrada de 150 quejas
    cuotas = {
        "entrega": 34,
        "producto_defectuoso": 32,
        "facturacion": 26,
        "atencion_recibida": 24,
        "problema_tecnico": 18,
        "otros": 16,
    }
    seleccionadas = []
    usados = set()
    for tipo, cuota in cuotas.items():
        pool = cubos[tipo]
        rng.shuffle(pool)
        tomadas = pool[:cuota]
        for item in tomadas:
            usados.add(item["review_id"])
            seleccionadas.append(item)

    if len(seleccionadas) < 150:
        sobrantes = [x for pool in cubos.values() for x in pool if x["review_id"] not in usados]
        rng.shuffle(sobrantes)
        seleccionadas.extend(sobrantes[: 150 - len(seleccionadas)])

    rng.shuffle(seleccionadas)
    seleccionadas = seleccionadas[:150]

    # Asignar 4 idiomas: 50 pt, 45 en, 30 fr, 25 es
    idiomas_objetivo = (["pt"] * 50) + (["en"] * 45) + (["fr"] * 30) + (["es"] * 25)
    for item, idioma in zip(seleccionadas, idiomas_objetivo):
        item["idioma_origen"] = idioma

    # Traducir lotes de en, fr y es (y obtener texto_es de referencia para revisar evaluación)
    idx_en = [i for i, x in enumerate(seleccionadas) if x["idioma_origen"] == "en"]
    idx_fr = [i for i, x in enumerate(seleccionadas) if x["idioma_origen"] == "fr"]
    idx_es = [i for i, x in enumerate(seleccionadas) if x["idioma_origen"] == "es"]

    trads_en = traductor.traducir_lote([seleccionadas[i]["texto_pt"] for i in idx_en], "en", "pt")
    trads_fr = traductor.traducir_lote([seleccionadas[i]["texto_pt"] for i in idx_fr], "fr", "pt")
    trads_es = traductor.traducir_lote([seleccionadas[i]["texto_pt"] for i in idx_es], "es", "pt")

    for i, t in zip(idx_en, trads_en):
        seleccionadas[i]["texto_final"] = t
    for i, t in zip(idx_fr, trads_fr):
        seleccionadas[i]["texto_final"] = t
    for i, t in zip(idx_es, trads_es):
        seleccionadas[i]["texto_final"] = t
    for x in seleccionadas:
        if x["idioma_origen"] == "pt":
            x["texto_final"] = x["texto_pt"]

    # Designar 25 fotos repartidas entre los 4 idiomas y 6 condiciones
    condiciones = list(FUENTES.keys())
    fotos_por_idioma = {"es": 7, "en": 7, "fr": 6, "pt": 5}
    cont_lang = {k: 0 for k in fotos_por_idioma}
    fotos_dir = config.BASE / "datos" / "fotos"
    ocr_sim_dir = config.BASE / "datos" / "ocr_simulado"
    ocr_sim_dir.mkdir(parents=True, exist_ok=True)

    fotos_indices = []
    for idx, x in enumerate(seleccionadas):
        lang = x["idioma_origen"]
        if cont_lang[lang] < fotos_por_idioma[lang]:
            cont_lang[lang] += 1
            fotos_indices.append(idx)

    assert len(fotos_indices) == 25, f"Se esperaban 25 fotos y hay {len(fotos_indices)}"

    filas_csv = []
    for idx, x in enumerate(seleccionadas, start=1):
        codigo = f"OLIST-{idx:03d}"
        x["codigo_externo"] = codigo
        canal = CANALES[idx % len(CANALES)]
        if (idx - 1) in fotos_indices:
            pos_foto = fotos_indices.index(idx - 1)
            cond = condiciones[pos_foto % len(condiciones)]
            nombre_foto = f"queja_{idx:03d}_{x['idioma_origen']}_{cond}.jpg"
            ruta_rel = f"datos/fotos/{nombre_foto}"
            renderizar_foto(x["texto_final"], cond, config.BASE / ruta_rel, seed=1000 + idx)
            (ocr_sim_dir / f"{Path(nombre_foto).stem}.txt").write_text(x["texto_final"], encoding="utf-8")
            x["formato"] = "foto"
            x["condicion_foto"] = cond
            x["ruta_foto"] = ruta_rel
            canal = "Carta postal / Nota foto"
        else:
            x["formato"] = "texto"
            x["condicion_foto"] = ""
            x["ruta_foto"] = ""

        filas_csv.append(
            {
                "codigo_externo": codigo,
                "formato": x["formato"],
                "texto_original": x["texto_final"] if x["formato"] == "texto" else "",
                "ruta_foto": x["ruta_foto"],
                "fecha": x["fecha"],
                "canal": canal,
                "producto": x["producto"],
                "condicion_foto": x["condicion_foto"],
                "idioma_origen": x["idioma_origen"],
            }
        )

    datos_dir = config.BASE / "datos"
    datos_dir.mkdir(parents=True, exist_ok=True)
    with (datos_dir / "quejas_dataset.csv").open("w", encoding="utf-8", newline="") as f:
        campos = list(filas_csv[0].keys())
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas_csv)

    # Seleccionar 50 de evaluación: 10 fotos (cubriendo todas las condiciones e idiomas) + 40 texto (10 por idioma)
    eval_fotos = []
    conds_vistas = set()
    for idx in fotos_indices:
        c = seleccionadas[idx]["condicion_foto"]
        if c not in conds_vistas:
            eval_fotos.append(seleccionadas[idx])
            conds_vistas.add(c)
    for idx in fotos_indices:
        if len(eval_fotos) >= 10:
            break
        if seleccionadas[idx] not in eval_fotos:
            eval_fotos.append(seleccionadas[idx])

    eval_texto = []
    for lang in ("pt", "en", "fr", "es"):
        pool_lang = [x for x in seleccionadas if x["formato"] == "texto" and x["idioma_origen"] == lang]
        eval_texto.extend(pool_lang[:10])
    eval_total = eval_fotos[:10] + eval_texto[:40]

    # Traducir a español las 50 de evaluación para verificación directa del etiquetado
    pt_eval = [x for x in eval_total if x["idioma_origen"] != "es"]
    if pt_eval:
        # Traducimos desde pt original para referencia limpia de revisión
        trads_ref = traductor.traducir_lote([x["texto_pt"] for x in pt_eval], "es", "pt")
        for x, tr in zip(pt_eval, trads_ref):
            x["texto_es_ref"] = tr
    for x in eval_total:
        if x["idioma_origen"] == "es":
            x["texto_es_ref"] = x["texto_final"]

    with (datos_dir / "evaluacion.csv").open("w", encoding="utf-8", newline="") as f:
        campos_ev = ["codigo_externo", "formato", "idioma_origen", "condicion_foto", "tipo_correcto", "texto_correcto", "texto_es_ref"]
        w = csv.DictWriter(f, fieldnames=campos_ev)
        w.writeheader()
        for x in eval_total:
            w.writerow(
                {
                    "codigo_externo": x["codigo_externo"],
                    "formato": x["formato"],
                    "idioma_origen": x["idioma_origen"],
                    "condicion_foto": x["condicion_foto"],
                    "tipo_correcto": x["tipo_semilla"],
                    "texto_correcto": x["texto_final"] if x["formato"] == "foto" else "",
                    "texto_es_ref": x["texto_es_ref"],
                }
            )

    print(f"Dataset preparado: {len(filas_csv)} quejas ({len(fotos_indices)} fotos) + {len(eval_total)} evaluación.")


if __name__ == "__main__":
    preparar()
