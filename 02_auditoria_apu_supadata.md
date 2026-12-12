# De un video de construcción a un APU auditable: Supadata y Python para revisar rendimientos y pérdidas

**Divulgación de IA:** este tutorial fue redactado con asistencia de ChatGPT a partir de un proyecto de estudio de Construcción Civil. El código se probó en modo demostración; la integración en vivo queda pendiente de verificación.

El análisis de precios unitarios, conocido como APU, permite estimar los recursos necesarios para ejecutar una unidad de una partida de construcción. Sin embargo, al estudiar mediante tutoriales, es fácil confundir una cantidad de material con un rendimiento de mano de obra, o copiar un porcentaje de pérdida que corresponde a otra obra. En este artículo desarrollaré un procedimiento diferente: usar una transcripción para localizar posibles enseñanzas, revisar sus supuestos y comprobar matemáticamente los valores antes de incorporarlos a un presupuesto. El objetivo no es construir una herramienta que decida por el profesional, sino reducir el tiempo dedicado a buscar antecedentes y facilitar su comprobación.

**Transparencia:** este artículo participa en el programa de recompensas de Supadata. Este es [mi enlace personal de referido](https://supadata.ai/r/H62Z5FCD). La publicación puede otorgarme créditos de la API. Los valores de los ejercicios son didácticos y no corresponden a una cotización de mercado ni a un rendimiento certificado.

## 1. Identificar la información que realmente necesitamos

Al preparar un APU no basta con encontrar una cifra expresada en un video. Se debe identificar la partida, su unidad de presupuesto, el recurso analizado, la unidad comercial y la condición bajo la cual se obtuvo el valor. Un rendimiento de doce metros cuadrados por jornada, por ejemplo, puede referirse a una cuadrilla completa o a un solo trabajador. Si se trata de una cuadrilla de dos trabajadores y ambos participan durante toda la jornada, la incidencia total de mano de obra no es igual a la de una sola persona. Este detalle puede alterar significativamente el costo directo.

En el caso de materiales, también se debe distinguir la superficie que realmente se instala de la superficie que debe comprarse. Las planchas, molduras y revestimientos suelen tener dimensiones comerciales que no coinciden exactamente con las del proyecto. El sobrante puede ser reutilizable o convertirse en pérdida definitiva. Por eso conviene estudiar los cortes, la modulación y las posibilidades de recuperación antes de elegir un factor. No hay una tasa de pérdida única que pueda aplicarse indistintamente a todas las partidas.

## 2. Usar Supadata para buscar candidatos, no para inventar rendimientos

La API permite solicitar los fragmentos de transcripción de un video con tiempos asociados. El script de este tutorial selecciona segmentos que contienen términos relacionados con presupuestos: rendimiento, cuadrilla, pérdidas y mano de obra, entre otros. En vez de publicar las transcripciones, genera un archivo CSV con la URL, los segundos de inicio y término, los términos encontrados y un estado de revisión. De esta manera, se puede volver al video original, leer el contexto y determinar si existe información suficiente para elaborar una ficha.

El filtrado por palabras clave es deliberadamente simple. Puede detectar menciones irrelevantes y también perder enseñanzas expresadas mediante otras palabras. No analiza imágenes ni reconoce automáticamente la estructura de una planilla. La selección debe considerarse solamente un índice de posibles fragmentos de interés. Conviene abrir el video alrededor del tiempo indicado, revisar el ejemplo completo y buscar los antecedentes que el expositor utilizó. Si la fuente no especifica las condiciones, el criterio debe permanecer como pendiente, en lugar de convertirse en un dato aparentemente comprobado.

## 3. Dos comprobaciones matemáticas que se pueden automatizar

Para el primer ejercicio, supongamos que se instalan ocho metros cuadrados de un material y que el formato comercial exige comprar diez metros cuadrados. Si el sobrante no puede reutilizarse, el factor de consumo es diez dividido por ocho, es decir, 1,25. El recargo sobre la superficie instalada es del veinticinco por ciento. No debe confundirse este recargo con la fracción de material comprado que sobra, que en este caso es dos dividido por diez, equivalente al veinte por ciento. Ambas expresiones tienen denominadores distintos y responden preguntas diferentes.

Para el segundo ejercicio, supongamos una cuadrilla de dos trabajadores que ejecuta doce unidades por jornada. Si cada integrante tiene un costo diario de treinta y cinco mil pesos chilenos, la incidencia total es dos dividido por doce, equivalente a aproximadamente 0,166667 jornadas-persona por unidad. El costo total de mano de obra de esa cuadrilla es aproximadamente 5.833,33 pesos por unidad. Si los trabajadores tienen costos diarios diferentes, cada rol debe calcularse por separado mediante su propia incidencia y costo. El programa no añade automáticamente leyes sociales, herramientas ni gastos generales, porque esas partidas requieren criterios y antecedentes adicionales.

## 4. Implementación en Python

Guarda este código como `auditor_apu.py`. Está escrito con módulos estándar de Python 3. En modo demostración utiliza únicamente los números del ejercicio anterior; en modo real consulta Supadata y exporta los candidatos a un archivo CSV. Configura la variable `SUPADATA_API_KEY` en tu terminal antes de usar una URL. Nunca incluyas tu clave en un repositorio público. Se utiliza el modo nativo para evitar activar la generación de subtítulos sin una decisión expresa. Si el servicio devuelve un trabajo pendiente o informa un error, el programa se detiene y pide revisar el estado en lugar de repetir la consulta.

```python
import argparse, json, os, csv, math
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError

def candidatos(url):
    key = os.environ.get('SUPADATA_API_KEY')
    if not key:
        raise RuntimeError('Define SUPADATA_API_KEY.')
    endpoint = 'https://api.supadata.ai/v1/transcript?' + urlencode({'url':url,'lang':'es','text':'false','mode':'native'})
    try:
        with urlopen(Request(endpoint,headers={'x-api-key':key}),timeout=30) as r:
            data=json.load(r)
    except HTTPError as e:
        raise RuntimeError(f'HTTP {e.code}: revisa la cuota; no se reintenta automáticamente.') from None
    if data.get('error') or data.get('jobId'):
        raise RuntimeError('Sin resultado inmediato: revisa el error o estado del trabajo.')
    partes=data.get('content',data.get('transcript',[]))
    if not isinstance(partes,list) or not partes:
        raise ValueError('Sin segmentos.')
    claves=('rendimiento','cuadrilla','pérdida','precio unitario','merma','mano de obra')
    for s in partes:
        t=s['text'].lower()
        coincidencias=[k for k in claves if k in t]
        if coincidencias:
            yield (url, s['offset']/1000, (s['offset']+s['duration'])/1000, ', '.join(coincidencias), 'pendiente de revisión humana')

def consumo_material(instalado, compra):
    if not all(math.isfinite(x) for x in (instalado,compra)) or instalado<=0 or compra<instalado:
        raise ValueError('Cantidades incompatibles.')
    return compra/instalado, (compra-instalado)/instalado*100

def mano_obra(rendimiento, trabajadores, costo_diario):
    if not all(math.isfinite(x) for x in (rendimiento,trabajadores,costo_diario)) or rendimiento<=0 or trabajadores<=0 or costo_diario<0:
        raise ValueError('Valores incompatibles.')
    incidencia=trabajadores/rendimiento
    return incidencia, incidencia*costo_diario

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--url'); p.add_argument('--demo',action='store_true'); p.add_argument('--csv',default='candidatos.csv'); a=p.parse_args()
    if a.demo:
        factor,merma=consumo_material(8,10)
        hd,costo=mano_obra(12,2,35000)
        print(f'Factor: {factor:.4f}; recargo: {merma:.2f}%')
        print(f'Incidencia: {hd:.6f} HD/unidad; costo: {costo:.2f} CLP/unidad')
    elif a.url:
        filas=list(candidatos(a.url))
        with open(a.csv,'w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f); w.writerow(['fuente','inicio_s','fin_s','tema','estado']); w.writerows(filas)
        print(f'{len(filas)} candidatos guardados, no validados.')
    else:
        p.error('Indica --demo o --url.')
```

## 5. Cómo ejecutar y aplicar el resultado

Ejecuta `python auditor_apu.py --demo` para comprobar las dos fórmulas sin gastar créditos. Después, cuando tengas cuota disponible, puedes usar `python auditor_apu.py --url "URL_DE_TU_VIDEO" --csv candidatos.csv`. Sustituye la dirección por un video accesible cuyo contenido puedas tratar legítimamente. El CSV se puede abrir en Excel. Su última columna indica que cada fragmento todavía necesita una revisión humana. Se recomienda añadir columnas para el recurso, unidad, valor, fuente complementaria, responsable de revisión y advertencia de aplicación.

Un buen control consiste en comparar el resultado con una cubicación independiente, una ficha técnica de fabricante o una medición de productividad registrada en terreno. Si las cifras no coinciden, no se debe elegir simplemente la más conveniente para el presupuesto. Hay que determinar si la diferencia proviene de la jornada, del método constructivo, de las pérdidas, del equipo utilizado o de un error de interpretación. Para las exigencias legales y normativas corresponde consultar las disposiciones vigentes y las condiciones contractuales de la obra, no deducirlas desde un tutorial.

Con este procedimiento es posible organizar el estudio de APU de manera reproducible y transparente. La tecnología sirve para localizar información; el cálculo ayuda a comprobar su coherencia, y la revisión profesional determina si resulta aplicable al proyecto. La combinación de estas tres etapas es mucho más útil que copiar cifras sin saber de dónde provienen.

## Referencias y alcance de la prueba

- [Supadata: SDK oficial y ejemplos de transcripción](https://github.com/supadata-ai/py).
- [Documentación de la API](https://docs.supadata.ai/).
- [Módulo CSV de Python](https://docs.python.org/3/library/csv.html).

La demostración matemática se ejecutó localmente y produjo los valores indicados. La búsqueda en vivo del script no se probó con una solicitud nueva debido al límite de créditos de la cuenta. El artículo no publica material privado, datos de clientes ni transcripciones íntegras de terceros.
