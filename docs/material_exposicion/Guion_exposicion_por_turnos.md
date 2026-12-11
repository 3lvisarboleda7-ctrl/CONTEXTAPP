# Guion de la exposición · ContextApp · 08/12/2026

Presentación: `Presentacion_exposicion_por_turnos.pptx` (24 diapositivas). Tres turnos, uno por persona, 20 minutos en total.

| Turno | Quién | Diapositivas | Tiempo |
|---|---|---|---|
| Presentación y Parte 1: Acciones realizadas | Steven | 1–11 | 6:00 |
| Parte 2: El software, arquitectura y módulos | Elvis | 12–17 | 7:00 |
| Parte 2: Módulo de aprendizaje automático y cierre | Juan | 18–24 | 6:15 |

Ritmo de referencia: unas 130 palabras por minuto. El tiempo entre corchetes es el acumulado al terminar cada diapositiva.

---

## Turno 1 · Steven (6:00)

### 1. Portada · 0:20 [0:20]
> Buenas tardes. Somos Elvis Arboleda, Juan Medina y Steven Cadillo, y presentamos ContextApp: un modelo que responde una pregunta, ¿es el dueño quien está usando el celular? Yo presento la aplicación y lo que hicimos para construirla; Elvis explica la arquitectura y los módulos, y Juan, el modelo.

### 2. El bloqueo de pantalla es de todo o nada · 0:40 [1:00]
> El bloqueo de pantalla protege hasta que alguien desbloquea. Después, todo queda a la vista. Si alguien toma el celular ya desbloqueado, porque lo prestamos, lo dejamos sobre la mesa o nos lo quitan, puede abrir el banco, la billetera o el correo. ContextApp agrega una segunda capa: un launcher, es decir, la pantalla de inicio, que decide justo antes de abrir una app crítica. Si el riesgo es bajo, la abre; si es medio, pide un PIN propio; si es alto, oculta todas las apps críticas.

### 3. Objetivo y propuesta de valor · 0:40 [1:40]
> Nuestro objetivo: que en cada apertura de una app crítica el celular estime si el uso se parece al de su dueño, con un modelo propio de cada persona que corre dentro del celular. Seguimos el pipeline del curso: contexto, procesamiento, decisión y adaptación.
>
> La propuesta de valor es esta: **el PIN aparece solo cuando el uso no se parece al del dueño**. El resto del tiempo, el dueño ni lo nota. Y un detalle de diseño: ninguna variable usa cuál app es, porque entonces el modelo aprendería a reconocer otro celular y no a otra persona.

### 4. Decide en milisegundos, sin internet · 0:25 [2:05]
> Al tocar el ícono, el launcher arma 49 variables de ese momento: dónde está, cuándo es y cómo se usa el celular. Corre el modelo dentro del celular: la decisión tarda 13 milisegundos de mediana, la más lenta 89, y la app consume alrededor del 0,6 % de la batería al día. No necesita internet para decidir.

### 5. Pensado para no molestar al dueño · 0:25 [2:30]
> Y está pensado para no molestar. Primero observa: en modo sombra evalúa sin pedir nada, hasta que un día cumple con pocas alertas. No delata cuáles son las apps críticas. El dueño puede pausar la protección o avisar que va a prestar el celular. Y todo funciona sin conexión.

### 6. Portada: 1. Acciones realizadas · 0:05 [2:35]
> Primera parte: las acciones que realizamos para desarrollar el trabajo.

### 7. Acciones realizadas · 1:10 [3:45]
> Fueron siete acciones.
> Uno, **redefinir**: tras su revisión del 6 de octubre pasamos de recomendar apps a la seguridad móvil, con dos hipótesis.
> Dos, **diseñar** antes de programar: cinco decisiones de arquitectura y el contrato de los 13 eventos.
> Tres, **construir**: nueve sprints de una semana con 27 historias de usuario.
> Cuatro, **recolectar**: desde la instalación en clase del 27 de octubre, 24 cuentas y 14 personas con datos reales.
> Cinco, **modelar**: siete algoritmos por persona y el corte oficial del 6 de diciembre.
> Seis, **probar en campo**: los tres usamos el launcher como dueños.
> Y siete, **validar** con usted: la instalación, la demo del 1 de diciembre y hoy.
> Abajo está cómo controlamos la calidad: cada cambio entró por pull request con la integración continua en verde y con pruebas que fallan si se rompe el código.

### 8. Historias de usuario: 4 épicas · 0:40 [4:25]
> Organizamos el trabajo en cuatro épicas: recolectar, procesar y vigilar, el modelo y la protección. Son 27 historias de usuario, entregadas en nueve sprints. Estimamos con Planning Poker y la escala de Fibonacci, priorizamos con MoSCoW y escribimos los criterios de aceptación en Gherkin, con una Definición de Hecho común.

### 9. 9 sprints de una semana · 0:35 [5:00]
> Cada sprint duró una semana, con un máximo de 21 puntos y una velocidad media de 17. El S2 bajó porque la instalación en clase se corrió una semana. A la derecha, las revisiones y las mejoras: tras la instalación, el histórico pasó a la PC porque la base gratuita no alcanzaba; y tras la demo con usted agregamos los dos casos, la comparación con una regla de ubicación y definimos mejor las variables.

### 10. El estudio · 0:30 [5:30]
> Al corte oficial del 6 de diciembre: 24 cuentas creadas, 14 personas que enviaron datos reales y 4 que cumplen la regla de validez, al menos 20 días con datos y 70 % de cobertura. Llegaron 160 421 eventos, entre ellos 67 676 aperturas de apps.

### 11. Prueba de campo · 0:30 [6:00]
> Y la prueba de campo: del 29 de noviembre al 5 de diciembre usamos el launcher como dueños. Fueron 241 evaluaciones; a nosotros mismos nos pidió el PIN en el 16,2 % de las aperturas, y dos de los tres activamos la protección. Con esto cierro la primera parte. Elvis explica el software.

---

## Turno 2 · Elvis (7:00)

### 12. Portada: 2. El software · 0:05 [6:05]
> Segunda parte: el software, su arquitectura y la función de cada módulo.

### 13. Implementación: la arquitectura · 1:00 [7:05]
> Arriba va el dato. El celular captura y envía a Supabase, que es la fuente de verdad. La PC del equipo escucha, pasa los eventos por RabbitMQ a la ingesta, la calidad y las paradas, y los guarda en PostgreSQL, con Grafana para vigilar.
> Abajo vuelve el modelo: se entrena en la PC con scikit-learn, se exporta a ONNX, se sube a Storage y el celular lo descarga. La regla de fondo: el celular nunca es autoridad, y la inferencia corre siempre en el celular, nunca en el servidor.

### 14. Arquitectura orientada a eventos · 2:00 [9:05]
> Este es el detalle de la parte orientada a eventos. Se lee de izquierda a derecha.
> **Productores:** la app envía uso, sesiones, ubicación, movimiento, estado del celular y simulacros; el launcher, cada evaluación de riesgo y la respuesta «Fui yo»; y Supabase, los cambios de consentimiento y los retiros.
> **Entrada:** todo pasa por el outbox de Supabase. El relay lo escucha con LISTEN/NOTIFY y lo publica en RabbitMQ.
> **Exchange:** contextapp.eventos es de tipo topic: copia cada evento a las colas que lo pidieron, según su routing key. Son 32 bindings. El evento entra una sola vez y lo reciben todos los interesados.
> **Colas:** cada servicio tiene la suya. Si uno se cae, sus eventos esperan sin afectar a los demás.
> **Vuelta:** Calidad y Registro también publican. La alerta y el modelo nuevo regresan al exchange y el relay los devuelve a Supabase, de donde el launcher baja su modelo.
> **Coreografía:** cuando alguien se retira, un solo evento llega a los cinco servicios y cada uno borra lo suyo, sin que nadie los coordine.
> **Errores:** un fallo pasajero se reintenta cada 5 segundos; uno permanente va a una cola de mensajes muertos. En 12 incidentes no perdimos ningún dato.

### 15. Módulos y sus funciones · 2:00 [11:05]
> Los módulos, ordenados por la etapa del curso.
> **Contexto:** la captura nativa en Kotlin registra aperturas, sesiones, ubicación y movimiento en segundo plano, con una cola local sin red; la app Flutter maneja el consentimiento, el estado, la pausa, el retiro y la copia de los datos.
> **Fuente de verdad:** Supabase guarda identidad, consentimientos, ubicaciones y modelos, con seguridad por fila; el relay conecta el outbox con RabbitMQ.
> **Procesamiento:** la ingesta valida cada evento contra su contrato y guarda el histórico; calidad mide la cobertura de cada participante y alerta; paradas calcula los lugares habituales; y ml prepara las 49 variables, entrena los siete algoritmos y exporta a ONNX.
> **Decisión:** el registro publica el modelo y comprueba su huella sha256; el launcher decide en el celular.
> **Adaptación:** el «Fui yo» y el juicio diario, con revisión humana.
> Debajo, lo transversal: la infraestructura en Docker y el contrato único de 13 eventos.

### 16. El recorrido de un dato · 1:00 [12:05]
> Sigamos una apertura de app. Uno, el celular la captura y la guarda en su cola local. Dos, la envía por RPC al outbox, que solo la acepta si hay consentimiento. Tres, el relay la publica en RabbitMQ. Cuatro, la ingesta la guarda en la PC sin duplicar, porque cada evento tiene su id. Cinco, con el histórico, ml entrena el modelo del dueño. Seis, el registro lo publica con su huella. Y siete, el celular lo baja y desde ahí decide sin red, en 13 milisegundos. Si la PC se apaga, nada se pierde: los eventos esperan en el outbox.

### 17. Umbrales y adaptación · 0:55 [13:00]
> Cada modelo trae dos umbrales, los percentiles 92 y 95 de los puntajes del propio dueño en sus aperturas críticas. Bajo el primero, abre; entre los dos, pide el PIN; sobre el segundo, oculta las críticas.
> La adaptación: cuando el dueño pone el PIN y responde «Fui yo», eso se registra. Un juicio diario busca más del 10 % de PIN en tres días, que indicaría un cambio de hábitos, y con 100 puntajes o más propone umbrales nuevos. Una persona los revisa antes de publicarlos, para que un impostor no pueda enseñarle al modelo con su propio uso. Ahora Juan, con el módulo de aprendizaje automático.

---

## Turno 3 · Juan (6:15)

### 18. Variables del modelo · 0:45 [13:45]
> Cada apertura se describe con señales agrupadas en tres conjuntos. **T**, tiempo y uso: la hora, el día, la categoría de la app y cuánto pasó desde el desbloqueo. **LT** añade la ubicación: la distancia a un lugar habitual y la frecuencia de ese lugar. **LTM** añade el movimiento: quieto, a pie o en vehículo. Entrenamos el mismo algoritmo con cada grupo para medir cuánto aporta cada señal. En total son 49 variables.

### 19. Siete algoritmos por participante · 0:45 [14:30]
> Comparamos siete algoritmos. Cuatro supervisados, que aprenden con usos del dueño y de otras personas: regresión logística, árbol de decisión, bosque aleatorio y una red neuronal. Y tres de una sola clase, que aprenden solo con el historial del dueño: k vecinos, Isolation Forest y autoencoder. En los cuatro participantes válidos ganó el bosque aleatorio: dos con LT y dos con LTM.

### 20. Cómo se elige y se mide · 0:45 [15:15]
> Dividimos por fechas. Entrenamos con los datos hasta el 16 de noviembre; del 17 al 23 elegimos el modelo y fijamos los umbrales; y del 24 de noviembre al 2 de diciembre medimos con esos ajustes fijos.
> Usamos cuatro métricas: el FAR, la proporción de usos ajenos que dejamos pasar; el FRR, la de usos del dueño que marcamos; el AUC, qué tan bien se separan ambos; y el EER, el error cuando FAR y FRR se igualan.

### 21. H1: la ubicación elevó el AUC · 1:00 [16:15]
> La hipótesis H1 pregunta si la ubicación mejora la detección. En el corte oficial del 6 de diciembre, el bosque aleatorio obtuvo un AUC de 0,689 solo con tiempo y uso, y de 0,898 al agregar la ubicación: una mejora de 0,209. Al sumar el movimiento se mantiene en 0,898. La señal que más aporta es dónde está el celular.

### 22. Modelo frente a una regla de ubicación · 0:45 [17:00]
> Pero ¿hace falta un modelo, o basta con pedir el PIN fuera de casa? Lo comparamos con esa regla, ajustando ambos para que molesten al dueño lo mismo: el 6,7 % de sus aperturas críticas. Con esa misma fricción, la regla dejó pasar el 58,5 % de los usos ajenos y el modelo el 41,2 %: 17,3 puntos menos. El modelo combina el lugar con la hora y la forma de uso.

### 23. Actualizar el modelo de un dueño · 1:00 [18:00]
> Actualizar el modelo de un dueño son cinco pasos: preparar sus variables, entrenar 21 candidatos, siete algoritmos por tres grupos, elegir el de mayor AUC en validación con sus umbrales, exportarlo a ONNX junto con su perfil de lugares y publicarlo. El registro comprueba la huella del modelo y del perfil antes de marcarlo vigente, así que el celular nunca usa un archivo a medias. El celular lo baja en su siguiente sincronización y lo usa desde la siguiente apertura, sin reiniciar nada.

### 24. Gracias · 0:30 [18:30]
> En resumen: un modelo propio por dueño, que decide en el celular en milisegundos y pide el PIN solo cuando el uso no se parece al suyo. Muchas gracias; quedamos atentos a sus preguntas.

---

## Margen y ajustes

- El guion suma unos **18:30**; el margen de 1:30 cubre los cambios de turno y las pausas.
- Si alguien se atrasa, recortar primero: diapositiva 9 (dejar solo la gráfica), 16 (decir los pasos sin el detalle) y 20 (solo las fechas).

## Preguntas probables

**¿La llamada al modelo es por evento?** No. La decisión es una llamada local y directa, en el mismo celular: al tocar una app crítica, el launcher calcula las 49 variables, ejecuta el modelo ONNX y compara el puntaje con los umbrales, sin red y sin pasar por el broker. Los eventos están antes y después de la decisión:
- **Antes:** el modelo llega al celular por la cadena de eventos. Registro publica `modelo.publicado`, el relay escribe la fila vigente en Supabase y el celular la consulta en su sincronización periódica (cada 15 minutos aproximadamente) y baja el archivo.
- **Después:** cada decisión se registra como un evento `riesgo.evaluado`, y la respuesta del dueño como `riesgo.confirmado`. Viajan por el outbox y el broker hasta Adaptación, que calcula la tasa de PIN y el juicio diario.

**¿Por qué la inferencia en el celular y no en el servidor?** Porque decide sin red, en milisegundos, y al servidor no le cuesta nada cada apertura.

**¿Por qué no usar la identidad de la app?** Un impostor usa otras apps: el modelo aprendería a reconocer otro celular, no a otra persona.
