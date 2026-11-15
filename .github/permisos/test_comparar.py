"""Pruebas de comparar.py, sin dependencias:

    python3 .github/permisos/test_comparar.py

Cada caso escribe un manifiesto y una lista en una carpeta temporal.
"""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comparar import comparar  # noqa: E402

CABECERA = ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android"\n'
            '    xmlns:tools="http://schemas.android.com/tools" package="pe.uni.contextapp">\n')
PIE = '    <application android:label="ContextApp" />\n</manifest>\n'
LISTA = "android.permission.INTERNET\nandroid.permission.ACCESS_FINE_LOCATION\n"


class Comparar(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(self.carpeta.cleanup)

    def correr(self, cuerpo, lista=LISTA, crudo=None):
        manifiesto = os.path.join(self.carpeta.name, "AndroidManifest.xml")
        ruta_lista = os.path.join(self.carpeta.name, "lista.txt")
        with open(manifiesto, "w", encoding="utf-8", newline="") as f:
            f.write(crudo if crudo is not None else CABECERA + cuerpo + PIE)
        with open(ruta_lista, "w", encoding="utf-8", newline="") as f:
            f.write(lista)
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            codigo = comparar(manifiesto, ruta_lista)
        return codigo, salida.getvalue()

    def los_dos(self, extra=""):
        return ('    <uses-permission android:name="android.permission.INTERNET" />\n'
                '    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />\n' + extra)

    def test_coinciden(self):
        codigo, salida = self.correr(self.los_dos())
        self.assertEqual(codigo, 0)
        self.assertIn("ok: 2 permisos", salida)

    def test_un_permiso_nuevo_falla(self):
        codigo, salida = self.correr(self.los_dos('    <uses-permission android:name="android.permission.CAMERA" />\n'))
        self.assertEqual(codigo, 1)
        self.assertIn("Permiso nuevo sin consentimiento: android.permission.CAMERA", salida)

    def test_un_permiso_quitado_falla(self):
        codigo, salida = self.correr('    <uses-permission android:name="android.permission.INTERNET" />\n')
        self.assertEqual(codigo, 1)
        self.assertIn("Falta un permiso congelado: android.permission.ACCESS_FINE_LOCATION", salida)

    def test_atributos_en_varias_lineas_como_los_escribe_gradle(self):
        # El caso del manifiesto fusionado: un plugin con maxSdkVersion.
        extra = ('    <uses-permission\n'
                 '        android:name="android.permission.WRITE_EXTERNAL_STORAGE"\n'
                 '        android:maxSdkVersion="28" />\n')
        codigo, salida = self.correr(self.los_dos(extra))
        self.assertEqual(codigo, 1)
        self.assertIn("android.permission.WRITE_EXTERNAL_STORAGE", salida)

    def test_nombre_en_la_linea_siguiente(self):
        extra = '    <uses-permission\n        android:name="android.permission.CAMERA" />\n'
        self.assertEqual(self.correr(self.los_dos(extra))[0], 1)

    def test_comillas_simples(self):
        extra = "    <uses-permission android:name='android.permission.CAMERA' />\n"
        self.assertEqual(self.correr(self.los_dos(extra))[0], 1)

    def test_uses_permission_sdk_23_tambien_cuenta(self):
        extra = '    <uses-permission-sdk-23 android:name="android.permission.CAMERA" />\n'
        codigo, salida = self.correr(self.los_dos(extra))
        self.assertEqual(codigo, 1)
        self.assertIn("android.permission.CAMERA", salida)

    def test_un_permiso_comentado_no_cuenta(self):
        cuerpo = ('    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />\n'
                  '    <!-- <uses-permission android:name="android.permission.INTERNET" /> -->\n')
        codigo, salida = self.correr(cuerpo)
        self.assertEqual(codigo, 1)
        self.assertIn("Falta un permiso congelado: android.permission.INTERNET", salida)

    def test_tools_node_remove_no_cuenta(self):
        extra = '    <uses-permission android:name="android.permission.CAMERA" tools:node="remove" />\n'
        self.assertEqual(self.correr(self.los_dos(extra))[0], 0)

    def test_repetido_con_y_sin_sdk_23_es_uno_solo(self):
        extra = '    <uses-permission-sdk-23 android:name="android.permission.INTERNET" />\n'
        self.assertEqual(self.correr(self.los_dos(extra))[0], 0)

    def test_query_all_packages_falla_aunque_este_en_la_lista(self):
        extra = '    <uses-permission android:name="android.permission.QUERY_ALL_PACKAGES" />\n'
        codigo, salida = self.correr(self.los_dos(extra), LISTA + "android.permission.QUERY_ALL_PACKAGES\n")
        self.assertEqual(codigo, 1)
        self.assertIn("QUERY_ALL_PACKAGES no se usa", salida)

    def test_query_all_packages_solo_con_el_nombre_exacto(self):
        otro = "com.ejemplo.QUERY_ALL_PACKAGES_LITE"
        extra = f'    <uses-permission android:name="{otro}" />\n'
        codigo, salida = self.correr(self.los_dos(extra), LISTA + otro + "\n")
        self.assertEqual(codigo, 0)
        self.assertNotIn("QUERY_ALL_PACKAGES no se usa", salida)

    def test_lista_con_comentarios_sangrias_y_crlf(self):
        lista = ("# los consentidos\r\n  # con sangría\r\n"
                 "  android.permission.INTERNET  \r\n\r\nandroid.permission.ACCESS_FINE_LOCATION\r\n")
        self.assertEqual(self.correr(self.los_dos(), lista)[0], 0)

    def test_manifiesto_inexistente_falla(self):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            codigo = comparar(os.path.join(self.carpeta.name, "no_existe.xml"), __file__)
        self.assertEqual(codigo, 1)
        self.assertIn("No encontré el manifiesto", salida.getvalue())

    def test_manifiesto_que_no_es_xml_falla(self):
        codigo, salida = self.correr("", crudo="<manifest><uses-permission")
        self.assertEqual(codigo, 1)
        self.assertIn("no es XML válido", salida)

    def test_los_manifiestos_del_repo_pasan(self):
        # El principal siempre; el fusionado solo si ya se generó con Gradle.
        raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        casos = [("mobile/android/app/src/main/AndroidManifest.xml", "principal.txt")]
        fusionado = ("mobile/build/app/intermediates/merged_manifest/recoleccionRelease/"
                     "processRecoleccionReleaseMainManifest/AndroidManifest.xml")
        if os.path.isfile(os.path.join(raiz, fusionado)):
            casos.append((fusionado, "recoleccion_fusionado.txt"))
        for manifiesto, lista in casos:
            with self.subTest(manifiesto=manifiesto), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(
                    comparar(os.path.join(raiz, manifiesto),
                             os.path.join(raiz, ".github/permisos", lista)), 0)



class ComoProceso(unittest.TestCase):
    """Lo que frena el CI es el código de salida del proceso, no el valor de comparar()."""

    SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "comparar.py")

    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(self.carpeta.cleanup)
        self.lista = os.path.join(self.carpeta.name, "lista.txt")
        self.resumen = os.path.join(self.carpeta.name, "resumen.md")
        with open(self.lista, "w", encoding="utf-8", newline="") as f:
            f.write("android.permission.INTERNET\n")

    def correr(self, *permisos, argumentos=None, extra=(), con_resumen=True):
        manifiesto = os.path.join(self.carpeta.name, "AndroidManifest.xml")
        with open(manifiesto, "w", encoding="utf-8", newline="") as f:
            f.write(CABECERA + "".join(
                f'    <uses-permission android:name="{p}" />\n' for p in permisos) + PIE)
        # En Windows el hijo escribe en cp1252 si no se le dice otra cosa.
        entorno = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
        entorno["PYTHONIOENCODING"] = "utf-8"
        if con_resumen:
            entorno["GITHUB_STEP_SUMMARY"] = self.resumen
        if argumentos is None:
            argumentos = [manifiesto, self.lista, *extra]
        return subprocess.run(
            [sys.executable, self.SCRIPT, *argumentos],
            capture_output=True, text=True, encoding="utf-8", env=entorno, check=False)

    def test_coinciden_sale_con_0(self):
        self.assertEqual(self.correr("android.permission.INTERNET").returncode, 0)

    def test_un_permiso_nuevo_sale_con_1_y_lo_anota_en_el_resumen(self):
        proceso = self.correr("android.permission.INTERNET", "android.permission.CAMERA")
        self.assertEqual(proceso.returncode, 1)
        self.assertIn("android.permission.CAMERA", proceso.stdout)
        with open(self.resumen, encoding="utf-8") as f:
            self.assertIn("android.permission.CAMERA", f.read())

    def test_sin_los_dos_argumentos_sale_con_2(self):
        proceso = self.correr(argumentos=[])
        self.assertEqual(proceso.returncode, 2)
        self.assertIn("Uso:", proceso.stderr)

    def test_con_un_argumento_de_mas_sale_con_2(self):
        proceso = self.correr("android.permission.INTERNET", extra=["sobra"])
        self.assertEqual(proceso.returncode, 2)
        self.assertIn("Uso:", proceso.stderr)

    def test_a_mano_sin_resumen_del_ci_tambien_falla_con_1(self):
        proceso = self.correr("android.permission.INTERNET", "android.permission.CAMERA",
                              con_resumen=False)
        self.assertEqual(proceso.returncode, 1)
        self.assertNotIn("Traceback", proceso.stderr)
        self.assertFalse(os.path.exists(self.resumen))


if __name__ == "__main__":
    unittest.main(verbosity=2)
