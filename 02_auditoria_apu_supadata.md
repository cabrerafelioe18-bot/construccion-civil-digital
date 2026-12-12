# De un video de construcción a un APU auditable: Supadata y Python para revisar rendimientos y pérdidas

**Divulgación de IA:** este tutorial fue redactado con asistencia de ChatGPT a partir de un proyecto de estudio de Construcción Civil. La transcripción se recuperó mediante la integración de Supadata en ChatGPT; el procesamiento Python se comprobó localmente con fragmentos de esa respuesta. La llamada HTTP directa desde Python sigue pendiente.

El análisis de precios unitarios, conocido como APU, permite estimar los recursos necesarios para ejecutar una unidad de una partida de construcción. Sin embargo, al estudiar mediante tutoriales, es fácil confundir una cantidad de material con un rendimiento de mano de obra, o copiar un porcentaje de pérdida que corresponde a otra obra. En este artículo desarrollaré un procedimiento diferente: usar una transcripción para localizar posibles enseñanzas, revisar sus supuestos y comprobar matemáticamente los valores antes de incorporarlos a un presupuesto. El objetivo no es construir una herramienta que decida por el profesional, sino reducir el tiempo dedicado a buscar antecedentes y facilitar su comprobación.

**Transparencia:** este artículo participa en el programa de recompensas de Supadata. Este es [mi enlace personal de referido](https://supadata.ai/r/H62Z5FCD). La publicación puede otorgarme créditos de la API. Los valores de los ejercicios son didácticos y no corresponden a una cotización de mercado ni a un rendimiento certificado.

## 1. Identificar la información que realmente necesitamos

Al preparar un APU no basta con encontrar una cifra expresada en un video. Se debe identificar la partida, su unidad de presupuesto, el recurso analizado, la unidad comercial y la condición bajo la cual se obtuvo el valor. Un rendimiento de doce metros cuadrados por jornada, por ejemplo, puede referirse a una cuadrilla completa o a un solo trabajador. Si se trata de una cuadrilla de dos trabajadores y ambos participan durante toda la jornada, la incidencia total de mano de obra no es igual a la de una sola persona. Este detalle puede alterar significativamente el costo directo.

En el caso de materiales, también se debe distinguir la superficie que realmente se instala de la superficie que debe comprarse. Las planchas, molduras y revestimientos suelen tener dimensiones comerciales que no coinciden exactamente con las del proyecto. El sobrante puede ser reutilizable o convertirse en pérdida definitiva. Por eso conviene estudiar los cortes, la modulación y las posibilidades de recuperación antes de elegir un factor. No hay una tasa de pérdida única que pueda aplicarse indistintamente a todas las partidas.

## 2. Usar Supadata para buscar candidatos, no para inventar rendimientos

La API permite solicitar los fragmentos de transcripción de un video con tiempos asociados. El script de este tutorial selecciona segmentos que contienen términos relacionados con presupuestos: rendimiento, cuadrilla, pérdidas y mano de obra, entre otros. En vez de publicar las transcripciones, genera un archivo CSV con la URL, los segundos de inicio y término, los términos encontrados y un estado de revisión. De esta manera, se puede volver al video original, leer el contexto y determinar si existe información suficiente para elaborar una ficha.

El filtrado por palabras clave es deliberadamente simple. Puede detectar menciones irrelevantes y también perder enseñanzas expresadas mediante otras palabras. No analiza imágenes ni reconoce automáticamente la estructura de una planilla. La selección debe considerarse solamente un índice de posibles fragmentos de interés. Conviene abrir el video alrededor del tiempo indicado, revisar el ejemplo completo y buscar los antecedentes que el expositor utilizó. Si la fuente no especifica las condiciones, el criterio debe permanecer como pendiente, en lugar de convertirse en un dato aparentemente comprobado.

## 3. Respuestas inmediatas y trabajos asíncronos

Una consulta a `GET /v1/transcript` puede devolver directamente una lista de segmentos o un identificador `jobId`. El cliente que solo acepta la primera respuesta falla cuando la extracción necesita más tiempo. La solución es conservar el identificador y consultar `GET /v1/transcript/{jobId}`, sin iniciar una extracción nueva. El ejemplo HTTP de este artículo realiza hasta 60 consultas de estado separadas por tres segundos. Si aparece un estado fallido, detiene el flujo; si se alcanza el límite, devuelve la dirección del mismo trabajo para poder retomarlo. Tampoco repite automáticamente las solicitudes que reciben un error HTTP, especialmente el 429 asociado a límites de consumo.

Estos son los estados que manejamos: queued (en cola), active (en ejecución), completed (terminado) y failed (fallido). El resultado terminado puede venir como contenido de la respuesta o bajo result. Se comprueba ambas posibilidades. El modo native solicita subtítulos existentes; auto es una elección explícita que permite recurrir a generación cuando proceda y puede consumir más créditos. Preferir español no garantiza que la respuesta sea española: cuando se trata de producción conviene revisar el idioma devuelto y ampliar los términos de búsqueda según el idioma real.

### Formato de respuesta

Este es un ejemplo abreviado, reconstruido con dos fragmentos recuperados previamente mediante Supadata, del video [Pérdida de materiales: cubrejunta, ProyectoRGC](https://youtu.be/YKBWhLkX2vc). Los tiempos se redondearon a segundos en el registro disponible y se expresaron aquí en milisegundos. No es el JSON íntegro ni una captura literal de la respuesta HTTP.

```json
{
  "lang": "es",
  "content": [
    {
      "text": "Esta cantidad corresponde al porcentaje de pérdida que tú debes considerar en este APU.",
      "offset": 232000,
      "duration": 41000
    },
    {
      "text": "Ya sumado al porcentaje de pérdida",
      "offset": 273000,
      "duration": 36000
    }
  ]
}
```

El campo content contiene los fragmentos. Offset expresa la posición inicial en milisegundos y duration su duración. Para localizar el pasaje, se divide offset por mil; para conocer el extremo final, se suma la duración antes de convertir. El script solo exporta los términos encontrados y la referencia temporal, sin publicar las transcripciones completas. Las coincidencias son candidatos a revisión, nunca rendimientos automáticamente aprobados.

## 4. Implementación HTTP con Python

El archivo [auditor_apu.py](auditor_apu.py) contiene este programa completo. Solo necesita Python 3 y sus módulos estándar. Para la ejecución real, configura SUPADATA_API_KEY como variable de entorno local, sin publicar su valor. El modo replay permite volver a procesar segmentos previamente obtenidos sin consumir créditos.

```python
import argparse, csv, json, os, time
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = 'https://api.supadata.ai/v1/transcript'
KEYWORDS = ('rendimiento', 'cuadrilla', 'pérdida', 'precio unitario', 'merma', 'mano de obra')


def get_json(url):
    key = os.environ['SUPADATA_API_KEY']
    try:
        with urlopen(Request(url, headers={'x-api-key': key}), timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f'HTTP {exc.code}: revisar cuota y permisos; sin reintento automático') from None


def transcript(url, get=get_json, pause=time.sleep, attempts=60, mode='native'):
    data = get(BASE + '?' + urlencode(dict(url=url, lang='es', text='false', mode=mode)))
    if data.get('error'):
        raise RuntimeError(str(data['error']))
    if data.get('jobId'):
        job = BASE + '/' + quote(data['jobId'], safe='')
        for _ in range(attempts):
            pause(3)
            data = get(job)
            status = data.get('status')
            if status == 'completed':
                return data.get('result') or data
            if status == 'failed' or data.get('error'):
                raise RuntimeError('Trabajo fallido: ' + str(data.get('error', 'sin detalle')))
            if status not in ('queued', 'active'):
                raise ValueError('Estado desconocido: ' + str(status))
        raise TimeoutError('Consulta el mismo trabajo: ' + job)
    return data


def export_csv(url, data, path):
    parts = data.get('content', data.get('transcript'))
    if not isinstance(parts, list) or not parts:
        raise ValueError('Se requieren segmentos con marcas temporales')
    rows = []
    for s in parts:
        start, duration = s['offset'], s['duration']
        if start < 0 or duration < 0:
            raise ValueError('Tiempo negativo')
        terms = [k for k in KEYWORDS if k in s['text'].casefold()]
        if terms:
            rows.append((url, start / 1000, (start + duration) / 1000,
                         ', '.join(terms), 'pendiente de revisión humana'))
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['fuente', 'inicio_s', 'fin_s', 'tema', 'estado'])
        writer.writerows(rows)
    return len(rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--url', required=True)
    p.add_argument('--replay', help='JSON local; no consulta la API')
    p.add_argument('--csv', default='candidatos.csv')
    p.add_argument('--mode', choices=['native', 'auto'], default='native')
    a = p.parse_args()
    if a.replay:
        with open(a.replay, encoding='utf-8') as f:
            data = json.load(f)
    else:
        data = transcript(a.url, mode=a.mode)
    print(f'{export_csv(a.url, data, a.csv)} candidatos; no validados')
```

Para reproducir el ejemplo local, descarga el programa y [ejemplo_replay.json](ejemplo_replay.json) en la misma carpeta y ejecuta:

```bash
python auditor_apu.py --url "https://youtu.be/YKBWhLkX2vc" --replay ejemplo_replay.json --csv candidatos.csv
```

Para consultar directamente el servicio cuando la cuenta disponga de cuota, ejecuta:

```bash
python auditor_apu.py --url "https://youtu.be/YKBWhLkX2vc" --csv candidatos.csv
```

### Resultado obtenido en la prueba local

Se recuperaron los subtítulos nativos de ese video mediante la integración Supadata en ChatGPT durante la investigación técnica previa. Después se reconstruyó una muestra breve a partir de dos fragmentos de esa recuperación y se ejecutó el programa Python con replay. El archivo [ejemplo.csv](ejemplo.csv) contiene las filas efectivamente producidas por ese procesamiento:

```csv
fuente,inicio_s,fin_s,tema,estado
https://youtu.be/YKBWhLkX2vc,232.0,273.0,pérdida,pendiente de revisión humana
https://youtu.be/YKBWhLkX2vc,273.0,309.0,pérdida,pendiente de revisión humana
```

El programa informó dos candidatos no validados. Se comprobó también el seguimiento de un trabajo asíncrono con respuestas simuladas en secuencia: identificador, en cola, activo y terminado. El archivo [test_auditor.py](test_auditor.py) contiene pruebas reproducibles sin llamadas externas. Estas pruebas verifican el tratamiento del resultado y la generación de CSV; no acreditan una llamada HTTP nueva desde el script. Esta distinción importa: un servicio puede haber funcionado mediante su conector y todavía faltar una prueba de autenticación, conectividad y respuesta desde un cliente propio.

## 5. Alternativa con el SDK oficial

Para quienes prefieren delegar la comunicación HTTP a la biblioteca oficial, Supadata ofrece su SDK de Python. Instálalo con `pip install supadata`. Este ejemplo utiliza las interfaces documentadas en el [repositorio oficial](https://github.com/supadata-ai/py) y entrega los segmentos al mismo exportador. No requiere instalar el SDK para ejecutar la variante HTTP. Este ejemplo de SDK está documentado, pero todavía no se ha ejecutado contra la API con nuestra cuenta.

```python
import os
import time
from supadata import Supadata
from auditor_apu import export_csv

url = "https://youtu.be/YKBWhLkX2vc"
client = Supadata(api_key=os.environ["SUPADATA_API_KEY"])
result = client.transcript(url=url, lang="es", text=False, mode="native")
if hasattr(result, "job_id"):
    for _ in range(60):
        time.sleep(3)
        job = client.transcript.get_job_status(result.job_id)
        if job.status == "completed":
            result = job.result
            break
        if job.status == "failed":
            raise RuntimeError(str(job.error))
    else:
        raise TimeoutError("Consulta de nuevo el mismo trabajo")
segments = [
    {"text": s.text, "offset": s.offset, "duration": s.duration}
    for s in result.content
]
print(export_csv(url, {"content": segments}, "candidatos_sdk.csv"))
```

En ambos enfoques la lógica de negocio permanece idéntica. Esto facilita comparar resultados y sustituir el cliente sin reescribir las reglas de selección. Si se organizan varios videos, conviene registrar la URL, idioma, fecha de extracción, modo, estado del trabajo y ubicación de la respuesta guardada localmente. Así se puede detectar si una fuente ya fue revisada, evitar solicitudes duplicadas y volver a ejecutar el analizador cuando se agreguen nuevas palabras clave. No se deben transformar silenciosamente segmentos sin narración técnica en registros de conocimiento.

## 6. Dos comprobaciones matemáticas que se pueden automatizar

Para el primer ejercicio, supongamos que se instalan ocho metros cuadrados de un material y que el formato comercial exige comprar diez metros cuadrados. Si el sobrante no puede reutilizarse, el factor de consumo es diez dividido por ocho, es decir, 1,25. El recargo sobre la superficie instalada es del veinticinco por ciento. No debe confundirse este recargo con la fracción de material comprado que sobra, que en este caso es dos dividido por diez, equivalente al veinte por ciento. Ambas expresiones tienen denominadores distintos y responden preguntas diferentes.

Para el segundo ejercicio, supongamos una cuadrilla de dos trabajadores que ejecuta doce unidades por jornada. Si cada integrante tiene un costo diario de treinta y cinco mil pesos chilenos, la incidencia total es dos dividido por doce, equivalente a aproximadamente 0,166667 jornadas-persona por unidad. El costo total de mano de obra de esa cuadrilla es aproximadamente 5.833,33 pesos por unidad. Si los trabajadores tienen costos diarios diferentes, cada rol debe calcularse por separado mediante su propia incidencia y costo. El programa no añade automáticamente leyes sociales, herramientas ni gastos generales, porque esas partidas requieren criterios y antecedentes adicionales.

## 7. De los candidatos a un APU

Abre el CSV en Excel o en otra herramienta de análisis. Para cada coincidencia, revisa el contexto del video y registra la unidad, el recurso, el rendimiento o consumo, la procedencia y las condiciones de aplicación. Un candidato de pérdida en el minuto 3:52 del video de cubrejunta, por ejemplo, permite buscar el razonamiento sobre cantidad comprada frente a cantidad instalada. El valor matemático se comprueba posteriormente y se distingue de una cifra de mercado. La ausencia de coincidencias tampoco implica ausencia de información: puede significar que se necesitan otros términos o una inspección visual.

Para llevar el método a un proyecto real, contrasta los resultados con planos, fichas de producto, mediciones de terreno, condiciones contractuales y normativa vigente. Si el método de instalación o la cuadrilla cambian, no transfieras el rendimiento de forma automática. El objetivo es conservar una relación rastreable entre cada dato y su evidencia, en vez de llenar un presupuesto con números difíciles de justificar.

## Referencias y estado de validación

- [Supadata: SDK oficial de Python](https://github.com/supadata-ai/py)
- [Documentación oficial de Supadata](https://docs.supadata.ai/)
- [Referencia de endpoints y trabajos asíncronos](https://github.com/supadata-ai/skills/blob/main/skills/supadata/references/video.md)
- [Video de referencia: ProyectoRGC](https://youtu.be/YKBWhLkX2vc)
- [CSV de Python](https://docs.python.org/3/library/csv.html)

**Validación:** recuperación previa de subtítulos reales mediante el conector Supadata; ejecución local del analizador y generación del CSV comprobadas; polling comprobado con respuestas simuladas. La llamada HTTP directa y el SDK en vivo todavía requieren créditos disponibles: la cuenta agotó la cuota mensual y devolvió HTTP 429. No se afirma haber realizado una consulta nueva desde Python. No se publicaron claves, bases privadas ni transcripciones completas.
