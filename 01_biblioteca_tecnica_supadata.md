# Cómo crear una biblioteca técnica de construcción con Supadata, Python y SQLite

**Divulgación de IA:** este tutorial fue redactado con asistencia de ChatGPT a partir de un proyecto de estudio de Construcción Civil. El código se probó en modo demostración; la integración en vivo queda pendiente de verificación.

Cuando se estudia Construcción Civil, es habitual consultar clases grabadas y tutoriales para entender un procedimiento que aparece en una asignatura. El problema no siempre es encontrar información, sino volver a encontrarla cuando se necesita. Una explicación útil sobre rendimientos puede quedar escondida en un video de una hora. Una fórmula de cubicación puede recordarse de manera incompleta, sin las condiciones que la acompañaban. Esta guía propone resolver ese problema mediante una biblioteca local, consultable y organizada por fuentes. Está pensada para estudiantes y profesionales que desean estudiar de manera activa, en lugar de acumular enlaces sin revisarlos.

**Transparencia:** este artículo participa en el programa de recompensas de Supadata. Si quieres conocer el servicio, puedes usar [mi enlace de referido](https://supadata.ai/r/H62Z5FCD). La publicación puede otorgarme créditos de uso de la API. El ejemplo es educativo; no constituye una recomendación comercial independiente ni una garantía de resultados.

## 1. Diseñar la biblioteca antes de recopilar información

La idea es separar la obtención de información de su interpretación. Una transcripción permite localizar lo que se dijo, pero no certifica que una afirmación sea correcta. Por ejemplo, un expositor puede indicar un rendimiento de excavación que solo funciona en el terreno y con el equipo de su ejercicio. Si guardamos el número sin contexto, podemos acabar usándolo para un presupuesto completamente distinto. Conviene conservar un identificador de la fuente, un intervalo temporal y, en una etapa posterior, una síntesis revisada con las limitaciones de aplicación.

SQLite resulta conveniente para una primera versión porque guarda los datos en un archivo local y Python incorpora herramientas para trabajar con él. En el ejemplo tendremos una tabla de videos y otra de segmentos. La primera identifica cada fuente mediante su URL. La segunda almacena la posición del fragmento, sus tiempos y el texto correspondiente. La clave foránea relaciona ambas tablas y la clave compuesta evita repetir el mismo número de segmento dentro de una fuente. Para una biblioteca más grande convendría normalizar los enlaces de YouTube para que una misma grabación con parámetros diferentes tenga un solo identificador.

## 2. Preparar el entorno y controlar el consumo

El script utiliza únicamente módulos incluidos en Python 3. No hace falta instalar un servidor de bases de datos ni contratar una plataforma de alojamiento. Para usar el servicio real, crea una cuenta en Supadata y obtén una clave de API desde su panel. Conserva esa clave como variable de entorno; no la pegues en el código ni la publiques en GitHub. En PowerShell puedes definirla durante la sesión con `$env:SUPADATA_API_KEY = "TU_CLAVE"`; en una terminal de Linux o macOS utiliza `export SUPADATA_API_KEY="TU_CLAVE"`. Sustituye el texto de ejemplo en tu propio equipo y evita compartir capturas que muestren el valor.

El programa solicita segmentos de transcripción nativos mediante la API de Supadata, con preferencia por español. Si el video no dispone de subtítulos, el procedimiento se detiene en lugar de activar automáticamente una generación mediante inteligencia artificial. Esta decisión busca controlar el consumo de créditos. Cuando el servicio devuelve un trabajo pendiente, el script consulta su estado durante un intervalo limitado. Si la cuota se agota o aparece un error, se detiene. No tiene sentido repetir indefinidamente una solicitud que no puede completarse.

## 3. Implementación completa

Guarda el siguiente código como `biblioteca.py`. Tiene un modo de demostración con dos frases propias, que permite probar la base de datos sin una clave de API y sin realizar solicitudes externas. El modo real requiere un video público accesible y la autorización necesaria para tratar su contenido. La biblioteca está destinada al estudio local: no se deben redistribuir transcripciones completas de terceros sin el permiso correspondiente.

```python
import argparse, json, os, sqlite3, time
from urllib.request import Request, urlopen
from urllib.parse import urlencode, quote
from urllib.error import HTTPError

BASE = 'https://api.supadata.ai/v1/transcript'

def obtener(url):
    key = os.environ.get('SUPADATA_API_KEY')
    if not key:
        raise RuntimeError('Define SUPADATA_API_KEY antes de consultar la API.')
    def get(endpoint):
        try:
            with urlopen(Request(endpoint, headers={'x-api-key': key}), timeout=30) as r:
                data = json.load(r)
        except HTTPError as e:
            raise RuntimeError(f'HTTP {e.code}: solicitud detenida; revisa cuota y permisos.') from None
        if data.get('error'):
            raise RuntimeError(str(data['error']))
        return data
    data = get(BASE + '?' + urlencode({'url': url, 'lang': 'es', 'text': 'false', 'mode': 'native'}))
    if data.get('jobId'):
        endpoint = BASE + '/' + quote(data['jobId'], safe='')
        for _ in range(60):
            time.sleep(2)
            data = get(endpoint)
            if data.get('status') == 'completed':
                data = data.get('result', data)
                break
            if data.get('status') == 'failed':
                raise RuntimeError('No se completó la transcripción.')
        else:
            raise RuntimeError('Trabajo sin terminar; consulta el estado antes de repetir.')
    return data

def guardar(db, url, data):
    segmentos = data.get('content', data.get('transcript', []))
    if not isinstance(segmentos, list) or not segmentos:
        raise ValueError('No hay segmentos disponibles.')
    filas = [(url, i, int(s['offset']), int(s['duration']), s['text']) for i,s in enumerate(segmentos)]
    with sqlite3.connect(db) as c:
        c.execute('PRAGMA foreign_keys=ON')
        c.execute('CREATE TABLE IF NOT EXISTS videos(url TEXT PRIMARY KEY, idioma TEXT)')
        c.execute('''CREATE TABLE IF NOT EXISTS segmentos(url TEXT REFERENCES videos(url),
          orden INTEGER, inicio_ms INTEGER, duracion_ms INTEGER, texto TEXT,
          PRIMARY KEY(url,orden))''')
        c.execute('INSERT INTO videos VALUES (?,?) ON CONFLICT(url) DO UPDATE SET idioma=excluded.idioma', (url, data.get('lang')))
        c.execute('DELETE FROM segmentos WHERE url=?', (url,))
        c.executemany('INSERT INTO segmentos VALUES (?,?,?,?,?)', filas)
        assert c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert not c.execute('PRAGMA foreign_key_check').fetchall()

def buscar(db, termino):
    with sqlite3.connect(db) as c:
        for url, ms, texto in c.execute('SELECT url,inicio_ms,texto FROM segmentos WHERE instr(lower(texto),lower(?))>0 ORDER BY url,inicio_ms', (termino,)):
            print(f'{url} | {ms/1000:.1f} s | {texto}')

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--url'); p.add_argument('--demo', action='store_true')
    p.add_argument('--db', default='biblioteca_local.sqlite'); p.add_argument('--buscar', default='rendimiento')
    a = p.parse_args()
    if a.demo:
        guardar(a.db, 'demo:clase-propia', {'lang':'es','content':[{'offset':12000,'duration':4000,'text':'El rendimiento relaciona cantidad y tiempo.'},{'offset':16000,'duration':4000,'text':'Verificar las unidades antes de calcular.'}]})
    elif a.url:
        guardar(a.db, a.url, obtener(a.url))
    else:
        p.error('Indica --demo o --url.')
    buscar(a.db, a.buscar)
```

## 4. Ejecutar y verificar los resultados

Primero ejecuta `python biblioteca.py --demo --buscar rendimiento`. Deberías obtener un fragmento que comienza en el segundo doce. Si vuelves a ejecutar la misma demostración, los segmentos se reemplazan dentro de la misma fuente en vez de acumular duplicados. Luego puedes probar con `python biblioteca.py --url "URL_DE_TU_VIDEO" --buscar rendimiento`, reemplazando la URL por la de una grabación propia o autorizada. El archivo se crea en la carpeta desde la que ejecutas el programa. Puedes elegir otro nombre mediante el argumento `--db`.

Las comprobaciones internas revisan la integridad de SQLite y la relación entre las tablas. Esto no significa que se haya validado el contenido técnico. Para comprobar el funcionamiento también conviene abrir una segunda sesión, buscar un término distinto y revisar si las marcas temporales corresponden a la grabación. La búsqueda de este ejemplo es literal y sencilla: no reconoce automáticamente sinónimos, variantes ortográficas ni errores del subtitulado. Una ampliación futura podría incorporar un índice de texto completo, una tabla de temas y un catálogo de documentos normativos.

## 5. Convertir los fragmentos en aprendizaje real

Un siguiente paso consiste en elaborar fichas técnicas a partir de los fragmentos encontrados. Cada ficha debería contener la afirmación del expositor, su interpretación, las unidades utilizadas, una referencia temporal y una advertencia. Si el video muestra una planilla, hay que contrastar los cálculos con la imagen cuando sea posible; una transcripción puede omitir columnas, decimales o símbolos. Si no existe narración técnica, el registro debe mantenerse pendiente de revisión. No se debe inventar una explicación para que el catálogo parezca completo.

La biblioteca tampoco reemplaza los planos, las especificaciones técnicas ni la normativa aplicable a una obra. Su utilidad es ayudar a descubrir antecedentes y formular preguntas mejores. Para estudiar un rendimiento, por ejemplo, el estudiante podría buscar primero la palabra correspondiente, revisar la fuente, identificar la cuadrilla y comprobar si la unidad es por hora, jornada o equipo. Solo después tendría sentido trasladar el criterio a un análisis de precios unitarios.

Este procedimiento permite pasar de un conjunto disperso de videos a un sistema de estudio con trazabilidad. La prioridad no es obtener el mayor número posible de registros, sino construir un conjunto que pueda revisarse, corregirse y mantenerse con el tiempo. Una base de datos pequeña, con fuentes claras y límites bien definidos, puede ser más útil que miles de fragmentos sin contexto.

## Referencias y alcance de la prueba

- [Documentación y ejemplos oficiales del SDK de Python](https://github.com/supadata-ai/py).
- [Documentación de Supadata](https://docs.supadata.ai/).
- [Documentación de sqlite3 en Python](https://docs.python.org/3/library/sqlite3.html).

El modo de demostración se ejecutó localmente dos veces. No se hizo una nueva llamada real a la API para probar este código porque la cuota de la cuenta estaba agotada. La integración en vivo deberá verificarse cuando haya créditos disponibles.
