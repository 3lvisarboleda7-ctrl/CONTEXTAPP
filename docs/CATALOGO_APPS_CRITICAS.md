# Catálogo inicial de apps críticas (J3)

**Responsable:** Juan. **Revisión y aplicación:** Elvis. Preparado el 11/10/2026 para la entrega del 13/10.

La tabla ya existe en `0003_catalogo_apps.sql`. La nueva migración carga nueve apps públicas y conserva el esquema, los permisos y la RLS. Repetir el SQL no duplica filas y no actualiza filas idénticas. Se creó el archivo mediante `supabase migration new catalogo_inicial_apps_criticas`.

## Paquetes contrastados con Google Play

| App | Paquete oficial | Categoría | Evidencia pública |
|---|---|---|---|
| Banca Móvil BCP | `com.bcp.bank.bcp` | banca | [Ficha de BCP](https://play.google.com/store/apps/details?id=com.bcp.bank.bcp) |
| Interbank APP | `pe.com.interbank.mobilebanking` | banca | [Ficha de Interbank Perú](https://play.google.com/store/apps/details?id=pe.com.interbank.mobilebanking) |
| BBVA Perú | `com.bbva.nxt_peru` | banca | [Ficha de BBVA Perú](https://play.google.com/store/apps/details?id=com.bbva.nxt_peru) |
| Scotiabank Perú | `pe.com.scotiabank.blpm.android.client` | banca | [Ficha de Scotiabank](https://play.google.com/store/apps/details?id=pe.com.scotiabank.blpm.android.client) |
| Nueva BanBif App | `pe.com.banbif.pnappmobile` | banca | [Ficha de BanBif](https://play.google.com/store/apps/details?id=pe.com.banbif.pnappmobile) |
| Banco de la Nación | `pe.com.bn.app.bancodelanacion` | banca | [Ficha del BN](https://play.google.com/store/apps/details?id=pe.com.bn.app.bancodelanacion) |
| Caja Huancayo | `com.cajahuancayo.cajahuancayo.appcajahuancayo` | banca | [Ficha de Caja Huancayo](https://play.google.com/store/apps/details?id=com.cajahuancayo.cajahuancayo.appcajahuancayo) |
| Yape | `com.bcp.innovacxion.yapeapp` | billetera | [Ficha de Yape](https://play.google.com/store/apps/details?id=com.bcp.innovacxion.yapeapp) |
| Bim | `com.pdp.bim` | billetera | [Ficha de Bim](https://play.google.com/store/apps/details?id=com.pdp.bim) |

Las nueve filas llevan `es_critica = true`. La ficha pública verifica el identificador publicado; **la validación con ADB sigue pendiente** y no se reemplaza por esta consulta.

Plin se ofrece dentro de apps bancarias: no se inventa un paquete independiente. Véase [BBVA Perú](https://www.bbva.pe/personas/servicios-digitales/funcionalidad-app-bbva.html). Tunki/izipayYA y otras cajas pueden añadirse tras confirmar su ficha oficial y el paquete instalado.

## Comprobación que debe realizar Juan

Con un celular propio que ya tenga esas apps, activar depuración USB, conectarlo y autorizar la computadora. Ejecutar:

```powershell
adb devices
adb shell pm list packages -3
```

Contrastar cada identificador de la tabla con el resultado; completar los que falten en otros celulares del equipo. No instalar apps bancarias solo para la prueba ni iniciar sesiones financieras. La lista personal completa no se sube al repositorio: registrar únicamente los paquetes públicos confirmados, fecha y versión de Android, sin seriales ni identidad del participante.

- [ ] Nueve paquetes comprobados con ADB.
- [ ] Elvis revisa el SQL y el resultado de las pruebas.
- [ ] Elvis aplica primero en dev y comprueba las nueve filas.
- [ ] Elvis coordina su aplicación en recolección después de la prueba en dev.

Archivo: [migración del catálogo inicial](../supabase/migrations/20261012043605_catalogo_inicial_apps_criticas.sql). Prueba: [11_catalogo_inicial.sql](../supabase/tests/11_catalogo_inicial.sql). La suite de catálogo existente aísla sus cinco filas dentro de una transacción con `ROLLBACK` para que la carga inicial no altere sus conteos.
