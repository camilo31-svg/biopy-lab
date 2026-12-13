# BioPy Lab 5.2

[Abrir BioPy Lab](https://camilo31-svg.github.io/biopy-lab/)

Practica Python para bioinformática con 100 retos por lección, 33 lecciones y 3.300 retos principales. Cada lección incluye 30 retos para localizar un bloque defectuoso o escoger una corrección que supere las pruebas. Las salidas se eligen entre opciones y puedes escribir el fragmento cuando un ejercicio lo pide. Cada fallo muestra una explicación antes de pasar a otro caso que evalúa la misma habilidad. La prueba Dios extremo usa un caso reservado y exige acertar seis retos a la primera para desbloquear la siguiente lección.

El currículo se basa en *Bioinformatics Programming Using Python*, de Mitchell L. Model, primera edición de O’Reilly. Cada lección identifica las páginas impresas de referencia. Los ejemplos y explicaciones usan datos didácticos y Python 3. El proyecto final de FASTA a TSV o SVG integra varios capítulos.

El progreso se guarda en el navegador. Exporta una copia desde **Mi progreso** para continuar en otro dispositivo.

Desde la barra superior puedes cambiar entre tema claro y oscuro o elegir una escala de texto y código con el botón **Aa**. También puedes ajustar la meta diaria en la ruta. El sitio incluye un icono para el acceso directo que añadas a tu pantalla de inicio.

La práctica guiada está al principio de cada lección. El botón triangular empieza o reanuda la sesión. La prueba de Dios extremo está al final.

## Compilar

Usa Python 3.10 o posterior. El código de la app y el banco de ejercicios están en `src`. Para generar la versión estática publicada en Pages, ejecuta el siguiente comando.

```shell
python src/build.py --output docs/index.html --web
```

GitHub Pages sirve `docs/index.html` desde `main`.
