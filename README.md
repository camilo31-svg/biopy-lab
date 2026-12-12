# BioPy Lab 4.0

[Abrir BioPy Lab](https://camilo31-svg.github.io/biopy-lab/)

Practica Python para bioinformática con 100 retos por lección, 33 lecciones y 3.300 retos principales. Cada fallo se corrige con una explicación y, cuando hay código ejecutable, una traza antes de pasar a una variante del mismo reto. La prueba Dios extremo exige acertar seis retos a la primera para desbloquear la siguiente lección.

El currículo se basa en *Bioinformatics Programming Using Python*, de Mitchell L. Model, primera edición de O’Reilly. Los ejemplos y explicaciones del sitio usan datos didácticos y Python 3.

El progreso se guarda en el navegador. Exporta una copia desde **Mi progreso** para continuar en otro dispositivo.

Puedes cambiar entre el tema claro y oscuro en la barra superior y ajustar la meta diaria en la ruta. El sitio también incluye un icono para el acceso directo que añadas a tu pantalla de inicio.

## Compilar

Usa Python 3.10 o posterior. El código de la app y el banco de ejercicios están en `src`. Para generar la versión estática publicada en Pages, ejecuta el siguiente comando.

```shell
python src/build.py --output docs/index.html --web
```

GitHub Pages sirve `docs/index.html` desde `main`.
