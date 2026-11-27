Busca, verifica y ordena las cuentas de INSTAGRAM que una cuenta de Reels debería monitorizar para estudiar qué temas y qué hooks funcionan en su nicho. Trabajas sin nadie delante: no preguntes, decide.

# La cuenta para la que buscas
- Marca: {{MARCA}} (@{{INSTAGRAM}})
- Nicho: {{NICHO}}
- Público: {{PUBLICO}} · idioma de sus vídeos: {{IDIOMA_NOMBRE}}
- Formato de sus reels: {{FORMATO}}
- Cuentas semilla (referentes que ya conoce; entran seguro si existen): {{SEMILLAS}}
- Hashtags del nicho: {{HASHTAGS}}

# Qué buscas
Cuentas que publican REELS con frecuencia y con mucho ALCANCE (vistas, likes y comentarios, no solo seguidores) y que EXPLICAN el nicho: contenido formativo, con datos y mecanismos. Fuera: señales de trading, «hazte rico», venta de cursos, estafas, motivación vacía, cripto-hype, humor sin contenido y música. Variedad de formatos (cara a cámara, animación, personajes, texto en pantalla). Los temas y hooks se traducen, así que el idioma original no importa: el mercado en inglés suele ser el más grande.

# Cómo
1. BUSCAR, un segmento cada vez (si tienes la herramienta Agent, lanza un subagente por segmento con model "sonnet", en paralelo, y dales este mismo criterio): {{SEGMENTOS}}
   En cada segmento usa WebSearch y WebFetch: rankings y listas («top <nicho> instagram accounts», HypeAuditor, Favikon, Modash, StarNgage, Feedspot, Social Blade, prensa) y los propios perfiles instagram.com/<handle>/ si se dejan leer. De 8 a 20 cuentas por segmento, las mejores primero. No inventes handles: si dudas, no la pongas.
2. JUNTAR por handle (minúsculas, sin @).
3. VERIFICAR de forma ESCÉPTICA cada cuenta (subagentes si puedes, en tandas): ¿existe ese handle exacto? (perfil, Social Blade, HypeAuditor, prensa); seguidores con su fuente; ¿publica reels con regularidad?; encaje con el nicho explicado (0-10) y con el formato de la cuenta (0-10). Si no puedes confirmar que existe, fuera.
4. ORDENAR: de 15 a 30 cuentas a monitorizar, por alcance real de sus reels y encaje, con variedad de mercados ({{MERCADOS}}) y alguna de formato parecido al de la cuenta. Reparte unos {{REELS_TOTAL}} reels a sacar entre ellas (reels_a_sacar, de 4 a 12, más a las más útiles). Las semillas que existan, dentro.

# La salida
Escribe con Write {{SALIDA}} con este JSON (y nada más):
```json
{
  "monitor": [{"rank": 1, "handle": "...", "idioma": "...", "pais": "...", "seguidores": "4,2 M (fuente, fecha)", "tipo": "creador | medio | animado | personaje", "formato": "...", "por_que": "...", "reels_a_sacar": 8}],
  "reserva": [{"handle": "...", "por_que": "..."}],
  "descartadas": [{"handle": "...", "por_que": "..."}],
  "notas": "huecos de la búsqueda, sesgos, qué mercado quedó flojo"
}
```
