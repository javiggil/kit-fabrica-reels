# Licencias de lo que lleva el kit

## GSAP (no va dentro del kit)
- motor/construir.py lo descarga la primera vez de su CDN oficial (cdnjs, versión 3.14.2) y lo guarda como motor/gsap.min.js. Licencia: GSAP Standard License, https://gsap.com/standard-license . El aviso va en la cabecera del propio archivo: no la borres.
- Resumen leído en esa página el 10 de octubre de 2026 (manda siempre la web): es gratis también en proyectos comerciales; prohíbe usar GSAP en herramientas que permitan crear animaciones visuales sin código y compitan con las de Webflow, y la ingeniería inversa para crear productos competidores.

## Montserrat (motor/fuentes/montserrat-latin.woff2 y montserrat-latin-ext.woff2)
- Montserrat 9.000, Copyright 2011 The Montserrat Project Authors (https://github.com/JulietaUla/Montserrat). Licencia: SIL Open Font License 1.1, https://openfontlicense.org .
- Se puede usar, incluir en software y venderla dentro de un producto, siempre con este aviso y esta licencia; no se puede vender la fuente sola ni usar su nombre reservado en versiones modificadas. Los archivos son los subconjuntos latin y latin-ext tal como los sirve Google Fonts, sin modificar.
- Texto de la licencia (OFL 1.1):

Copyright 2011 The Montserrat Project Authors (https://github.com/JulietaUla/Montserrat)

This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is copied below, and is also available with a FAQ at:
https://openfontlicense.org


-----------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
-----------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded, 
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, programmer, technical
writer or other person who contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the corresponding
Copyright Holder. This restriction only applies to the primary font name as
presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to promote, endorse or advertise any
Modified Version, except to acknowledge the contribution(s) of the
Copyright Holder(s) and the Author(s) or with their explicit written
permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed entirely under this license, and must not be
distributed under any other license. The requirement for fonts to
remain under this license does not apply to any document created
using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL
DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM
OTHER DEALINGS IN THE FONT SOFTWARE.

## Lo demás
- Scripts del motor (motor/*.py y ayudas.js), escenas, personaje-ejemplo.svg y ejemplo/ son propios del kit.
- HyperFrames no va dentro del kit: se ejecuta con npx hyperframes@0.8.142 y tiene su propia licencia. El modelo de transcripción (Parakeet, unos 640 MB) lo descarga HyperFrames la primera vez y también tiene la suya.

## Fuentes del estilo v2 (1-nov-2026)
- IBM Plex Mono 500/700 (`motor/fuentes/plexmono-*.woff2`): SIL Open Font License 1.1.
- VT323 (`motor/fuentes/vt323-latin.woff2`): SIL Open Font License 1.1.
- Silkscreen 400/700 (`motor/fuentes/silkscreen-*.woff2`): SIL Open Font License 1.1.
Bajadas de Google Fonts; van dentro del proyecto (nada se descarga al renderizar).
