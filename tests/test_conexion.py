"""La conexión con LanguageTool, contra un servidor de mentira (no hace falta Java).

    .venv\\Scripts\\python.exe -m unittest tests.test_conexion
"""
import json
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from corrector.motores import languagetool
from corrector.motores.languagetool import ServidorLT


class _Peticion(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"                    # como el de Java: la conexión se queda abierta

    def setup(self):
        super().setup()
        self.server.conexiones += 1

    def do_POST(self):
        datos = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
        texto = datos["text"][0]
        if texto == "falla":
            contenido, estado = b"Error: algo va mal", 500
        else:
            contenido, estado = json.dumps({"matches": [{"message": texto}] * self.server.marcas}).encode("utf-8"), 200
        self.send_response(estado)
        self.send_header("Content-Length", str(len(contenido)))
        self.end_headers()
        self.wfile.write(contenido)
        if self.server.cuelga:                       # cierra sin avisar, como hace Java con las paradas
            self.close_connection = True

    def log_message(self, *_):
        pass


class _Proceso:
    """Java, vivo o cerrado."""
    def __init__(self, vivo=True):
        self.vivo = vivo

    def poll(self):
        return None if self.vivo else 1

    def wait(self, _espera=None):
        return self.poll()

    def terminate(self):
        self.vivo = False


class PruebasConexion(unittest.TestCase):
    def setUp(self):
        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), _Peticion)
        self.servidor.daemon_threads = True
        self.servidor.conexiones, self.servidor.marcas, self.servidor.cuelga = 0, 1, False
        threading.Thread(target=self.servidor.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.addCleanup(self.servidor.server_close)
        self.addCleanup(self.servidor.shutdown)
        self.lt = ServidorLT(None, Path(tempfile.mkdtemp(prefix="prueba_conexion_")))
        self.lt._puerto = self.servidor.server_address[1]
        self.lt._proceso = _Proceso()
        self.lt._cambiar(languagetool.LISTO)
        self.addCleanup(self.lt.detener)

    def test_reutiliza_la_conexion(self):
        for i in range(5):
            self.assertEqual(self.lt.revisar(f"texto {i}"), [{"message": f"texto {i}"}])
        self.assertEqual(self.servidor.conexiones, 1)

    def test_respuesta_grande(self):
        self.servidor.marcas = 5_000                 # más de 64 KB
        self.assertEqual(len(self.lt.revisar("Un texto con muchísimas faltas, una detrás de otra.")), 5_000)

    def test_conexion_cerrada_sin_avisar(self):
        self.servidor.cuelga = True
        inicio = time.perf_counter()
        for i in range(5):
            self.assertEqual(self.lt.revisar(f"texto {i}"), [{"message": f"texto {i}"}])
            time.sleep(0.05)
        self.assertLess(time.perf_counter() - inicio, 1.5)   # sin las pausas de los reintentos

    def test_conexion_parada_mucho_tiempo(self):
        vieja, languagetool._CONEXION_VIEJA = languagetool._CONEXION_VIEJA, 0
        try:
            self.lt.revisar("uno")
            self.lt.revisar("dos")
        finally:
            languagetool._CONEXION_VIEJA = vieja
        self.assertEqual(self.servidor.conexiones, 2)

    def test_varias_a_la_vez(self):
        with ThreadPoolExecutor(8) as hilos:
            salida = list(hilos.map(lambda i: self.lt.revisar(f"texto {i}")[0]["message"], range(80)))
        self.assertEqual(salida, [f"texto {i}" for i in range(80)])
        self.assertLessEqual(self.servidor.conexiones, 8)

    def test_error_del_servidor(self):
        with self.assertRaisesRegex(RuntimeError, "respondió 500: Error: algo va mal"):
            self.lt.revisar("falla")
        self.assertEqual(self.lt.revisar("sigue"), [{"message": "sigue"}])

    def test_java_cerrado(self):
        self.lt.revisar("uno")
        self.servidor.shutdown()
        self.servidor.server_close()
        self.lt._conexiones.cerrar()
        self.lt._proceso.vivo = False
        with self.assertRaises(OSError):
            self.lt.revisar("dos")
        self.assertEqual(self.lt.estado, languagetool.ERROR)


if __name__ == "__main__":
    unittest.main()
