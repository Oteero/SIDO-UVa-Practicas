"""Comparativa real de prompts (Ampliación 1 - diapo 71) sobre Azure OpenAI y Translator."""
import pathlib
import sys

BASE_PROYECTO = pathlib.Path(__file__).resolve().parents[1] / "crm-azure-alumnos"
PASO6 = BASE_PROYECTO / "paso6_respuesta_ia"
sys.path.insert(0, str(PASO6))

from servicios import language, respuesta_ia, traductor, vision  # noqa: E402


def main():
    muestra = BASE_PROYECTO / "muestras" / "complaint_en.jpg"
    datos = muestra.read_bytes()

    ocr = vision.extraer_texto(muestra.name, datos)
    traduccion = traductor.traducir_a_espanol(ocr)
    analisis = language.analizar_mensaje(traduccion["texto_es"])
    tipo = language.clasificar_mensaje(traduccion["texto_es"], analisis["sentimiento"])

    prompt_a = respuesta_ia.cargar_prompt()
    prompt_b = prompt_a + "\nResponde en tono muy informal y con un emoji."

    borrador_a = respuesta_ia.generar_respuesta(ocr, traduccion["idioma"], tipo, instrucciones=prompt_a)
    borrador_a_es = traductor.traducir_a_espanol(borrador_a, traduccion["idioma"])["texto_es"]

    borrador_b = respuesta_ia.generar_respuesta(ocr, traduccion["idioma"], tipo, instrucciones=prompt_b)
    borrador_b_es = traductor.traducir_a_espanol(borrador_b, traduccion["idioma"])["texto_es"]

    salida = pathlib.Path(__file__).with_name("comparativa_prompts.md")
    contenido = f"""# Comparativa real de prompts en Microsoft Foundry (`gpt-4.1-mini`)

**Muestra utilizada:** `complaint_en.jpg`
**Idioma detectado:** `{traduccion["idioma"]}` | **Tipo clasificado:** `{tipo}` | **Sentimiento:** `{analisis["etiqueta"]}`

## Texto reconocido (Azure AI Vision OCR real)

```text
{ocr}
```

## Prompt A — Tono profesional (`prompt_respuesta.txt`)

- **Borrador original (`{traduccion["idioma"]}`):**

> {borrador_a}

- **Traducción al español (Azure AI Translator real):**

> {borrador_a_es}

## Prompt B — Tono informal con emoji (ampliación diapo 67 / 71)

Se añade al final del prompt: `Responde en tono muy informal y con un emoji.`

- **Borrador original (`{traduccion["idioma"]}`):**

> {borrador_b}

- **Traducción al español (Azure AI Translator real):**

> {borrador_b_es}
"""
    salida.write_text(contenido, encoding="utf-8")
    print(f"Comparativa guardada en: {salida}")


if __name__ == "__main__":
    main()
