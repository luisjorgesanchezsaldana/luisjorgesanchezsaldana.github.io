# luisjorgesanchezsaldana.github.io

Página académica de Luis Jorge Sánchez Saldaña (Facultad de Ciencias, UNAM).

- `index.html`: página principal (inglés/español)
- `cursos/`: cursos de topología algebraica y teoría de grupos; `cursos/topologia-algebraica-curso.html` es la vista de curso (notas y video lado a lado), que lee el temario de `topologia-algebraica.html` y las notas de `cursos/notas/`
- `og-image.png`: imagen de vista previa para redes
- `publications.html`, `coauthors.html`, `students.html`, `courses.html`, `contact.html`: una página por sección
- `assets/site.css` y `assets/site.js`: estilos y datos compartidos (publicaciones, coautores y estudiantes se editan en `site.js`)
- `tools/nueva-nota.py`, `tools/verificar-notas.py` y `tools/indice-curso.py`: notas de los videos del curso de topología algebraica (ver `cursos/notas/CONVENCIONES.md`); `indice-curso.py` genera el índice del buscador, la página de erratas y los PDF por unidad; `tools/ejercicios.py` compila los ejercicios de práctica de `cursos/ejercicios/`
- `tools/version-assets.py`: después de editar `assets/`, ejecutarlo para que los navegadores carguen la versión nueva
