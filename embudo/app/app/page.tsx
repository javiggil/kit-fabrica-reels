// La portada mínima: esta web solo existe para las guías del Instagram de la cuenta. Sin enlaces a las guías (cada
// una se llega por su código, por DM) y sin indexar nada que no sea esto.
import e from '../lib/embudo/embudo.module.css'
import { config } from '../lib/embudo/config'

export default function Portada() {
  const c = config()
  return (
    <div className={e.raiz}>
      <main className={e.columna}>
        <h1 className={e.titulo}>{c.nombreWeb || 'Guías'}</h1>
        <p className={e.entrada}>
          Aquí viven las guías de los vídeos{c.marca ? ` de ${c.marca}` : ''}. Para pedir una, comenta su palabra en el Reel y te la mandamos por mensaje directo.
        </p>
        <footer className={e.pie}>
          {c.avisoLegal && <span>{c.avisoLegal}</span>}
          <a href={c.enlacePrivacidad}>Privacidad</a>
        </footer>
      </main>
    </div>
  )
}
