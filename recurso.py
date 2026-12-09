"""Datos que se piden en segundo plano y se enseñan cuando llegan: «cargando» -> el valor, o ("error", texto, hora) que se reintenta pasado un rato.
Era un patrón copiado en cada pantalla (diccionario de estado + hilo + aviso a la ventana); aquí está una sola vez. No importa nada de la app y no toca Tk:
el aviso (`aviso`) lo manda el llamador, normalmente `ui.notify(...)`, que encola un evento para el hilo principal."""
import threading
import time

CARGANDO = "cargando"


def es_error(valor):
    return isinstance(valor, tuple) and len(valor) == 3 and valor[0] == "error"


def cargar(estado, clave, funcion, aviso=None, reintento=90, repintar=False, caduca=None):
    """Valor guardado en `estado[clave]` o, si no lo hay, lo pide en un hilo y devuelve «cargando».

    estado    diccionario del llamador (clave -> «cargando» | valor | ("error", texto, hora)); el llamador puede seguir leyéndolo
    funcion   sin argumentos, se ejecuta en el hilo; lo que devuelva es el valor
    aviso     sin argumentos, se llama al terminar (bien o mal) para que la pantalla se repinte
    reintento segundos tras los que un error se vuelve a pedir
    repintar  si es True, pasado `reintento` el error se borra y se avisa solo (para pantallas que no se repintan por sí mismas)
    caduca    función(valor) -> bool: un valor bueno que «caduca» se vuelve a pedir
    """
    got = estado.get(clave)
    if es_error(got) and time.time() - got[2] > reintento:
        got = None   # un fallo puntual (sin red, la fuente caída) no se queda para toda la sesión
    if got is not None and got != CARGANDO and not es_error(got) and caduca and caduca(got):
        got = None
    if got is not None:
        return got
    estado[clave] = CARGANDO

    def go():
        try:
            valor = funcion()
        except Exception as e:
            valor = ("error", str(e), time.time())
            if repintar:
                def olvidar():
                    if es_error(estado.get(clave)):
                        estado.pop(clave, None)
                    if aviso:
                        aviso()
                t = threading.Timer(reintento + 5, olvidar)
                t.daemon = True
                t.start()
        estado[clave] = valor
        if aviso:
            aviso()
    threading.Thread(target=go, daemon=True).start()
    return CARGANDO
