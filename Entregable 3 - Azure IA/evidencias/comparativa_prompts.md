# Comparativa real de prompts en Microsoft Foundry (`gpt-4.1-mini`)

**Muestra utilizada:** `complaint_en.jpg`
**Idioma detectado:** `en` | **Tipo clasificado:** `queja` | **Sentimiento:** `Mixto`

## Texto reconocido (Azure AI Vision OCR real)

```text
My router still does not work.
Three visits did not fix it.
Please help me solve this.
```

## Prompt A — Tono profesional (`prompt_respuesta.txt`)

- **Borrador original (`en`):**

> Dear Customer,

We are sorry to hear that your router is still not working despite the visits made. To assist you further, we recommend contacting our technical support team again to review your case in detail and explore additional solutions. Your satisfaction is important to us, and we want to ensure your issue is resolved as soon as possible.

Thank you for your patience.

Best regards,  
Equipo de Atención al Cliente

- **Traducción al español (Azure AI Translator real):**

> Estimado cliente, 

Lamentamos saber que su router sigue sin funcionar a pesar de las visitas realizadas. Para ayudarle aún más, recomendamos que contacte de nuevo con nuestro equipo de soporte técnico para revisar su caso en detalle y explorar soluciones adicionales. Su satisfacción es importante para nosotros y queremos asegurarnos de que su problema se resuelva lo antes posible. 

Gracias por tu paciencia. 

Saludos cordiales,   
Equipo de Atención al Cliente

## Prompt B — Tono informal con emoji (ampliación diapo 67 / 71)

Se añade al final del prompt: `Responde en tono muy informal y con un emoji.`

- **Borrador original (`en`):**

> Hi! Sorry to hear your router is still giving you trouble after three visits 😕. We totally get how frustrating that must be. To help you better, could you please confirm your account details or any reference number you have? That way, we can check the situation and see what can be done next. Thanks for your patience!

Equipo de Atención al Cliente

- **Traducción al español (Azure AI Translator real):**

> ¡Hola! Siento que tu router siga dándote problemas después de tres visitas 😕. Entendemos perfectamente lo frustrante que debe de ser. Para ayudarte mejor, ¿podrías confirmar los datos de tu cuenta o cualquier número de referencia que tengas? Así podremos comprobar la situación y ver qué se puede hacer a continuación. ¡Gracias por tu paciencia! 

Equipo de Atención al Cliente
