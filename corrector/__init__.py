"""Deus Machina Corrector: ortografía, gramática y estilo en español, 100 % local."""

APP_NOMBRE = "Deus Machina Corrector"
APP_ROTULO = ("Deus Machina", "Corrector et Emendator")   # solo como rótulo dentro de la app, nunca en documentos
APP_EXE = "DeusMachinaCorrector"         # nombre del ejecutable y de su carpeta en dist\\
APP_ID = "CorrectorTextosLocal"          # carpeta de datos: es el nombre anterior de la app; no cambiarlo o se
                                         # perderían los ajustes y las palabras ignoradas de quien ya la usa
APP_EDITOR = "DEUS MACHINA"              # carpeta del editor en %LOCALAPPDATA%: los datos van en <editor>\\<APP_ID>
APP_VERSION = "1.4.1"
APP_AUTOR = "DoMiNaTh0R"
APP_AUTOR_NOMBRE = "Kevin González"
APP_ANIO = "2026"
APP_LICENCIA = "GNU AGPL v3"
APP_REPO = "https://github.com/DoMiNaTh0R/DEUS-MACHINA-CORRECTOR"
# SHA-256 de los certificados con los que el autor firma: la app solo instala actualizaciones firmadas con uno
# de ellos. Para cambiar de certificado, publica antes una versión firmada con el actual que incluya los dos.
APP_CERTIFICADOS = ("42c610ba7312fddaf65dc64c9ccaca97448477fb84cd0ac464ade9f5e8e1c8b7",)
APP_USER_MODEL_ID = "DoMiNaTh0R.CorrectorTextosLocal"
