# Mapa de stakeholders de ContextApp

**Para:** la presentación final del 08/12. **Expone:** Steven.
**Qué es un stakeholder:** toda persona, grupo u organización que puede afectar al proyecto o verse afectado por él (Freeman; PMBOK). Una ley o una tecnología no lo es por sí sola: el stakeholder es quien está detrás, por ejemplo la autoridad que hace cumplir la ley o la empresa dueña de la plataforma.
**Método:** matriz de **poder e interés** (Mendelow). Cada interesado se ubica según cuánto puede afectar al proyecto (poder) y cuánto le afecta el proyecto (interés). El cuadrante dice cómo se le gestiona.

![Matriz de poder e interés](MAPA_STAKEHOLDERS.png)

| Cuadrante | Poder | Interés | Estrategia |
|---|---|---|---|
| **Gestionar de cerca** | Alto | Alto | Involucrar en las decisiones y revisar con ellos cada avance |
| **Mantener satisfecho** | Alto | Bajo | Cumplir sus reglas y condiciones sin cargarlos de información |
| **Mantener informado** | Bajo | Alto | Comunicar con claridad qué pasa y qué pueden hacer |
| **Monitorear** | Bajo | Bajo | Vigilar cambios con poco esfuerzo |

---

## 1. Los interesados

### Gestionar de cerca

| Interesado | Qué espera | Poder sobre el proyecto | Cómo se gestionó (evidencia) |
|---|---|---|---|
| **Profesor del curso** (FIIS-UNI) | Un modelo predictivo bien evaluado, alineado al pipeline del curso | Define los requisitos, las fechas y la nota | Requisitos del 06/10 (PLAN §5.1); puntos de control, como la instalación en clase del 27/10 y la demo del 01/12, donde pidió los dos casos, la comparación con una regla y definir bien las variables; adelantó la presentación al 08/12 y el plan se ajustó (versión 2.4) |
| **Equipo** (Elvis, Steven, Juan) | Terminar con un modelo defendible y aprobar | Construye y decide todo lo técnico | Un dueño por módulo (CODEOWNERS), PR con revisión, `PENDIENTES.md` repartido por fecha y persona |
| **Participantes del estudio** (20+ personas reales) | Que la app no les moleste, no gaste batería y proteja sus datos | Sin ellos no hay datos; pueden pausar, revocar o retirarse en cualquier momento | Consentimiento firmado y por tipo de dato; copia de sus datos en la app; carta del profesor y hoja informativa para dar confianza (PLAN §6.6); actualizaciones avisadas antes al grupo |

### Mantener satisfecho

| Interesado | Qué espera | Poder sobre el proyecto | Cómo se gestionó (evidencia) |
|---|---|---|---|
| **Autoridad Nacional de Protección de Datos Personales** (Ministerio de Justicia; hace cumplir la Ley 29733 y su Reglamento, D.S. 016-2024-JUS) | Que los datos personales se traten con consentimiento, finalidad y seguridad | Puede sancionar un mal tratamiento de datos | Consentimiento con el contenido mínimo de la ley; minimización (nombre de app con *hash* si no está en el catálogo, coordenadas con 4 decimales, sin IMEI); derecho de acceso con `fn_exportar_datos`; los datos nunca entran a git |
| **UNI / FIIS** | Que un proyecto con su nombre sea ético y serio | Respaldo institucional del estudio | Carta de presentación firmada por el profesor, con el escudo de la UNI |
| **Google (dueño de Android)** | Que las apps respeten sus reglas de permisos y batería | Decide qué puede hacer una app: Android 10+ no deja leer el IMEI y ninguna app puede bloquear a otra | Permisos congelados en el CI (`permisos.yml`); identificador UUID en vez del IMEI; protección mediante un launcher, la única vía legítima |
| **Supabase** (proveedor de la base de datos) | Que el uso quepa en el plan gratuito | Límite de 500 MB: si se llena, la base pasa a solo lectura | Histórico en la PC del equipo (plan 2.2) y outbox de 3 días, para caber hasta 80 personas |

### Mantener informado

| Interesado | Qué espera | Poder sobre el proyecto | Cómo se gestionó (evidencia) |
|---|---|---|---|
| **Dueños de celular** (usuarios futuros del launcher) | No perder el banco ni el correo si alguien toma su celular desbloqueado, sin que el PIN les moleste | Bajo hoy, pero son a quienes sirve el producto | Launcher con PIN u ocultamiento; sombra hasta que el modelo se ajuste; «Fui yo» y umbrales calibrados para pedir pocas veces el PIN |
| **Voluntarios de los simulacros** (personas que usan el celular de un participante en su presencia) | Saber qué hacen y que no se usarán sus datos personales | Bajo, pero sin ellos no hay casos de «otra persona» | Consentimiento aparte para simulacros (PLAN §6.3); sin transacciones reales |
| **Compañeros de clase** (posibles participantes) | Entender el estudio antes de instalar | Bajo; deciden si participan | Instalación en clase del 27/10, guía de instalación y QR de descarga |

### Monitorear

| Interesado | Qué espera | Poder sobre el proyecto | Cómo se gestionó (evidencia) |
|---|---|---|---|
| **Fabricantes de celulares** (Xiaomi, Samsung, Motorola, Huawei) | Ahorrar batería, aunque detengan apps en segundo plano | Medio: pueden cortar la captura sin aviso | Pasos por marca en la guía de instalación; panel de cobertura y alerta si alguien deja de enviar |
| **Bancos y billeteras** (BCP, Interbank, BBVA, Yape, Plin…) | Que sus clientes no sufran fraude | Bajo sobre el proyecto, que no toca sus apps | Catálogo de apps críticas; el launcher solo decide qué íconos muestra, nunca modifica sus apps |
| **GitHub** (CI y publicación de la APK) | Uso dentro de sus límites | Bajo | CI por módulo y publicación automática; vigilante que recrea la rama de producción si se borra |

---

## 2. Qué se aprendió

- **Lo que más condicionó el diseño fueron organizaciones externas con mucho poder y poco interés:** Google, la Autoridad Nacional de Protección de Datos Personales y Supabase, a través de sus reglas. Por Google, la protección es un launcher en lugar de bloquear apps; por la autoridad, hay consentimiento por tipo de dato, UUID en vez del IMEI y minimización; por Supabase, el histórico está en la PC.
- **Los participantes tienen poco poder individual, pero todo depende de ellos:** por eso la confianza al reclutar (carta, hoja informativa, copia de datos) fue parte del plan desde el inicio.
- **Las peticiones del profesor entraron al backlog:** la comparación con una regla de solo ubicación es la HU-26.

## 3. Cómo presentarlo (1 minuto)

1. Mostrar la matriz y explicar los cuatro cuadrantes en una frase.
2. Detenerse en los tres de «gestionar de cerca» y decir cómo se gestionó a cada uno.
3. Cerrar con el aprendizaje: lo que más condicionó el diseño fueron organizaciones externas con mucho poder y poco interés (Google, la Autoridad de Protección de Datos y Supabase), a través de sus reglas.
