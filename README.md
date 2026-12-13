# BioPy Lab 5.3

[Abrir BioPy Lab](https://camilo31-svg.github.io/biopy-lab/)

Practica Python para bioinformática con 150 retos por lección, 33 lecciones y 4.950 retos principales. Cada lección recupera los 100 retos de la versión 5.1, suma los 30 de depuración de la 5.2 y añade 20 de práctica general. Las salidas se eligen entre opciones y solo se escribe al completar un fragmento de código. Después de 144 retos de práctica, la prueba Dios extremo exige acertar los seis retos finales a la primera para avanzar.

El currículo se basa en *Bioinformatics Programming Using Python*, de Mitchell L. Model, primera edición de O’Reilly. Cada lección identifica las páginas impresas de referencia. Los ejemplos y explicaciones usan datos didácticos y Python 3. El proyecto final de FASTA a TSV o SVG integra varios capítulos.

El progreso se guarda en el navegador. Los exámenes aprobados siguen desbloqueando la ruta después de la ampliación. Exporta una copia desde **Mi progreso** para continuar en otro dispositivo.

Desde la barra superior puedes cambiar entre tema claro y oscuro o elegir una escala de texto y código con el botón **Aa**. También puedes ajustar la meta diaria en la ruta. El sitio incluye un icono para el acceso directo que añadas a tu pantalla de inicio.

La práctica guiada está al principio de cada lección. El botón triangular empieza o reanuda la sesión. La prueba de Dios extremo está al final.

## Compilar

Usa Python 3.10 o posterior. Los casos de práctica y de ampliación están en `src/casos.txt` y `src/casos_ampliacion.txt`. El archivo `src/depuracion_52.json.gz` conserva los retos de depuración publicados en la 5.2. Para generar la versión estática publicada en Pages, ejecuta el siguiente comando.

```shell
python src/build.py --output docs/index.html --web
```

GitHub Pages sirve `docs/index.html` desde `main`.
