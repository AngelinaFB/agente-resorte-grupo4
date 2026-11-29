import cv2, csv, math
import numpy as np
from scipy.signal import find_peaks


MIN_DISTANCIA_CLIC_PX = 20.0
ADVERTENCIA_DISTANCIA_CLIC_PX = 80.0
ADVERTENCIA_INCERTEZA_RELATIVA = 0.05
LIMITE_INCERTEZA_RELATIVA = 20.0
ADVERTENCIA_SIGMA_LARGO_RELATIVA = 0.01
ADVERTENCIA_SIGMA_CLICK_PX = 2.0
MIN_DIMENSION_CUADRO_M = 0.02
MAX_DIMENSION_CUADRO_M = 20.0

UNIDADES_LONGITUD = {"m": 1.0, "cm": 0.01, "mm": 0.001}


def _es_finito(valor):
    try:
        return math.isfinite(float(valor))
    except (TypeError, ValueError):
        return False


def _punto_valido(punto):
    if not isinstance(punto, (list, tuple)) or len(punto) < 2:
        return False
    return _es_finito(punto[0]) and _es_finito(punto[1])


class EscalaCalibracion(tuple):
    """Escala (px/m, σ) con metadatos experimentales y estado de validación."""

    def __new__(cls, valor, sigma, metadatos=None):
        objeto = tuple.__new__(cls, (float(valor), float(sigma)))
        objeto.metadatos = dict(metadatos or {})
        return objeto

    @property
    def valor(self):
        return self[0]

    @property
    def sigma(self):
        return self[1]

    @property
    def validacion(self):
        return dict(self.metadatos.get("validacion") or {})

    @property
    def advertencias(self):
        return list(self.validacion.get("advertencias") or [])

    @property
    def errores(self):
        return list(self.validacion.get("errores") or [])

    @property
    def bloquea(self):
        return bool(self.validacion.get("bloquea", False))


def marcar_dos_puntos(video):
    """Abre el primer cuadro; clic en los dos extremos de la regla. Devuelve [(x1,y1),(x2,y2)]."""
    cap = cv2.VideoCapture(video)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError("No se pudo leer el video")
    puntos = []

    def click(evento, x, y, *_):
        if evento == cv2.EVENT_LBUTTONDOWN and len(puntos) < 2:
            puntos.append((x, y))
            cv2.circle(frame, (x, y), 4, (0, 255, 0), -1)

    cv2.namedWindow("Regla: 2 clicks, Enter para terminar")
    cv2.setMouseCallback("Regla: 2 clicks, Enter para terminar", click)
    while True:
        cv2.imshow("Regla: 2 clicks, Enter para terminar", frame)
        if cv2.waitKey(20) == 13 and len(puntos) == 2:
            break
    cv2.destroyAllWindows()
    return puntos


def dimensiones_video(ruta):
    """Devuelve (ancho_px, alto_px) del primer cuadro, o None si no se puede leer."""
    cap = cv2.VideoCapture(str(ruta))
    ok, cuadro = cap.read()
    cap.release()
    if not ok or cuadro is None:
        return None
    alto, ancho = cuadro.shape[:2]
    return float(ancho), float(alto)


def comparar_escala_referencia(valor, sigma, referencia, sigma_referencia=None):
    """Comparación informativa contra una calibración externa; nunca la reemplaza."""
    if not _es_finito(valor) or not _es_finito(referencia) or float(referencia) <= 0:
        return None
    valor, referencia = float(valor), float(referencia)
    sigma = float(sigma) if _es_finito(sigma) else 0.0
    sigma_ref = float(sigma_referencia) if _es_finito(sigma_referencia) else 0.0
    diferencia = valor - referencia
    desviacion = math.hypot(sigma, sigma_ref)
    return {
        "referencia_px_por_m": referencia,
        "sigma_referencia_px_por_m": sigma_ref,
        "diferencia_px_por_m": diferencia,
        "diferencia_relativa": diferencia / referencia,
        "diferencia_relativa_pct": 100.0 * diferencia / referencia,
        "z": abs(diferencia) / desviacion if desviacion > 0 else None,
        "observacion": (
            "Referencia experimental externa. Se informa sólo para comparar; "
            "no se usa para generar ni corregir resultados."
        ),
    }


def a_metros_valor(valor, unidad):
    """Convierte un valor con su unidad (m, cm o mm) a metros."""
    if unidad not in UNIDADES_LONGITUD:
        raise ValueError(f"unidad no soportada: {unidad!r}; use m, cm o mm")
    if not _es_finito(valor):
        raise ValueError("el valor debe ser un número finito")
    return float(valor) * UNIDADES_LONGITUD[unidad]


def longitud_desde_etiquetas(etiqueta1, etiqueta2, unidad,
                             sigma_etiqueta1=None, sigma_etiqueta2=None,
                             sigma_longitud=None):
    """Convierte dos etiquetas visibles de la regla en longitud e incerteza (m).

    - Diferencia firmada (etiqueta2 − etiqueta1) en la unidad original y
      longitud en metros como valor absoluto de esa diferencia.
    - Incerteza: se usa la de la longitud total si se dio; si no, se combinan en
      cuadratura las de ambas etiquetas (se asumen independientes). Nunca se
      duplican contribuciones y no se inventa ningún valor.
    """
    if unidad not in UNIDADES_LONGITUD:
        raise ValueError(f"unidad no soportada: {unidad!r}; use m, cm o mm")
    for nombre, valor in (("etiqueta1", etiqueta1), ("etiqueta2", etiqueta2)):
        if not _es_finito(valor):
            raise ValueError(f"la {nombre} debe ser un número finito")
    e1, e2 = float(etiqueta1), float(etiqueta2)
    factor = UNIDADES_LONGITUD[unidad]
    diferencia = e2 - e1
    longitud_m = abs(diferencia) * factor
    if longitud_m <= 0:
        raise ValueError("las dos etiquetas deben ser distintas (longitud positiva)")

    if sigma_longitud is not None:
        if not _es_finito(sigma_longitud) or float(sigma_longitud) <= 0:
            raise ValueError("la incerteza de la longitud debe ser positiva")
        sigma_m = float(sigma_longitud) * factor
        metodo = "incerteza de la longitud total ingresada"
        sigma_e1 = sigma_e2 = None
    else:
        if sigma_etiqueta1 is None and sigma_etiqueta2 is None:
            raise ValueError(
                "falta la incerteza: ingresá la de la longitud total o las de "
                "ambas etiquetas (no se inventan valores)"
            )
        if sigma_etiqueta1 is None or sigma_etiqueta2 is None:
            raise ValueError("completá las incertidumbres de ambas etiquetas")
        for nombre, valor in (("sigma_etiqueta1", sigma_etiqueta1),
                              ("sigma_etiqueta2", sigma_etiqueta2)):
            if not _es_finito(valor) or float(valor) <= 0:
                raise ValueError(f"la {nombre} debe ser positiva")
        s1 = float(sigma_etiqueta1) * factor
        s2 = float(sigma_etiqueta2) * factor
        sigma_m = math.hypot(s1, s2)
        metodo = "incertidumbres por etiqueta combinadas en cuadratura (independientes)"
        sigma_e1, sigma_e2 = float(sigma_etiqueta1), float(sigma_etiqueta2)

    return {
        "etiqueta1": e1,
        "etiqueta2": e2,
        "unidad": unidad,
        "diferencia": diferencia,
        "diferencia_m": diferencia * factor,
        "longitud_m": longitud_m,
        "sigma_longitud_m": sigma_m,
        "sigma_metodo": metodo,
        "sigma_etiqueta1": sigma_e1,
        "sigma_etiqueta2": sigma_e2,
    }


def efecto_marcas_proximas(distancia_px, sigma_punto_px=1.0):
    """Explica el efecto de marcas próximas sobre la incerteza de la escala."""
    if distancia_px is None:
        return None
    if not _es_finito(distancia_px) or float(distancia_px) <= 0:
        raise ValueError("la distancia entre marcas debe ser finita y positiva")
    if (float(distancia_px) < MIN_DISTANCIA_CLIC_PX
            or float(distancia_px) >= ADVERTENCIA_DISTANCIA_CLIC_PX):
        return None
    distancia_px = float(distancia_px)
    sigma_punto_px = (
        float(sigma_punto_px)
        if _es_finito(sigma_punto_px) and float(sigma_punto_px) > 0
        else 1.0
    )
    sigma_relativa = math.sqrt(2.0) * sigma_punto_px / distancia_px
    return (
        f"Las marcas están a {distancia_px:.1f} px, por debajo del mínimo recomendado "
        f"de {ADVERTENCIA_DISTANCIA_CLIC_PX:.0f} px. El marcado aporta ~"
        f"{100.0 * sigma_relativa:.1f} % a la incerteza relativa de la escala "
        f"(σ_s/s ≈ √2·σ_px/d); separá más las marcas para reducirla."
    )


def validar_calibracion(p1=None, p2=None, largo_m=None, sigma_largo_m=None,
                        sigma_punto_px=None, valor=None, sigma=None,
                        ancho_px=None, alto_px=None, confirmar_advertencias=False):
    """Aplica criterios de calidad a la calibración, sin imponer un valor de escala."""
    errores = []
    advertencias = []
    distancia_px = None
    sigma_distancia_px = None
    sigma_relativa = None
    dimension_cuadro_m = None

    if not _es_finito(valor) or float(valor) <= 0:
        errores.append("la escala calculada debe ser finita y mayor que cero")
    else:
        valor = float(valor)

    if not _es_finito(sigma) or float(sigma) <= 0:
        errores.append("falta una incerteza positiva de la escala")
    else:
        sigma = float(sigma)

    if _es_finito(valor) and _es_finito(sigma) and valor > 0:
        sigma_relativa = sigma / valor

    if p1 is not None or p2 is not None:
        if not _punto_valido(p1) or not _punto_valido(p2):
            errores.append("las coordenadas de los dos clics deben ser finitas")
        else:
            p1 = (float(p1[0]), float(p1[1]))
            p2 = (float(p2[0]), float(p2[1]))
            distancia_px = float(math.hypot(p2[0] - p1[0], p2[1] - p1[1]))
            if distancia_px <= 0:
                errores.append("los dos clics son el mismo punto")
            elif distancia_px < MIN_DISTANCIA_CLIC_PX:
                errores.append(
                    f"los clics están a {distancia_px:.1f} px; el mínimo para calibrar es "
                    f"{MIN_DISTANCIA_CLIC_PX:.0f} px"
                )
            elif distancia_px < ADVERTENCIA_DISTANCIA_CLIC_PX:
                advertencias.append(efecto_marcas_proximas(distancia_px, sigma_punto_px))

        if not _es_finito(sigma_punto_px) or float(sigma_punto_px) <= 0:
            errores.append("falta una incerteza positiva del marcado de puntos (px)")
        else:
            sigma_punto_px = float(sigma_punto_px)
            if sigma_punto_px > ADVERTENCIA_SIGMA_CLICK_PX:
                advertencias.append(
                    f"la incerteza del marcado ({sigma_punto_px:g} px) es grande"
                )
            if distancia_px and distancia_px > 0:
                sigma_distancia_px = math.sqrt(2) * sigma_punto_px

        if not _es_finito(largo_m) or float(largo_m) <= 0:
            errores.append("la longitud real de la regla debe ser finita y mayor que cero")
        else:
            largo_m = float(largo_m)
            if not _es_finito(sigma_largo_m) or float(sigma_largo_m) <= 0:
                errores.append("falta una incerteza positiva de la longitud real")
            else:
                sigma_largo_m = float(sigma_largo_m)
                if sigma_largo_m / largo_m > ADVERTENCIA_SIGMA_LARGO_RELATIVA:
                    advertencias.append(
                        "la incerteza relativa de la longitud supera el "
                        f"{100 * ADVERTENCIA_SIGMA_LARGO_RELATIVA:g} %"
                    )

    if sigma_relativa is not None:
        if sigma_relativa > LIMITE_INCERTEZA_RELATIVA / 100.0:
            errores.append(
                "la incerteza relativa de la escala supera el "
                f"{LIMITE_INCERTEZA_RELATIVA:g} %; no se puede justificar la calibración"
            )
        elif sigma_relativa > ADVERTENCIA_INCERTEZA_RELATIVA:
            advertencias.append(
                f"la incerteza relativa de la escala es {100 * sigma_relativa:.2f} %, "
                f"por encima del {100 * ADVERTENCIA_INCERTEZA_RELATIVA:g} % recomendado"
            )

    if _es_finito(ancho_px) and _es_finito(alto_px) and _es_finito(valor) and valor > 0:
        ancho_m = float(ancho_px) / valor
        alto_m = float(alto_px) / valor
        dimension_cuadro_m = {"ancho_m": ancho_m, "alto_m": alto_m}
        if not (MIN_DIMENSION_CUADRO_M <= ancho_m <= MAX_DIMENSION_CUADRO_M
                and MIN_DIMENSION_CUADRO_M <= alto_m <= MAX_DIMENSION_CUADRO_M):
            advertencias.append(
                "la escala implica un cuadro de "
                f"{ancho_m:.3g} × {alto_m:.3g} m; revisá las marcas y la longitud ingresada"
            )

    if errores:
        estado = "invalida"
        bloquea = True
    elif advertencias and not confirmar_advertencias:
        estado = "requiere_confirmacion"
        bloquea = True
    elif advertencias:
        estado = "confirmada_con_advertencias"
        bloquea = False
    else:
        estado = "valida"
        bloquea = False

    motivo_bloqueo = ""
    if bloquea:
        if errores:
            motivo_bloqueo = errores[0]
        elif advertencias:
            motivo_bloqueo = "hay advertencias de calibración sin confirmar"

    return {
        "estado": estado,
        "valida": estado in ("valida", "confirmada_con_advertencias"),
        "bloquea": bloquea,
        "errores": errores,
        "advertencias": advertencias,
        "confirmacion_requerida": bool(advertencias and not errores and not confirmar_advertencias),
        "confirmada": bool(confirmar_advertencias),
        "motivo_bloqueo": motivo_bloqueo,
        "distancia_px": distancia_px,
        "sigma_distancia_px": sigma_distancia_px,
        "incerteza_relativa": sigma_relativa,
        "dimension_cuadro_m": dimension_cuadro_m,
    }


def escala_px_por_m(p1, p2, largo_m, sigma_largo_m=None, sigma_punto_px=1.0,
                    ancho_px=None, alto_px=None, confirmar_advertencias=False,
                    origen="regla marcada con clics", escala_referencia=None,
                    sigma_referencia=None):
    """Calcula s = distancia_px / longitud_m con trazabilidad y validación."""
    distancia_px = float("nan")
    sigma_distancia_px = float("nan")
    longitud = float(largo_m) if _es_finito(largo_m) else float("nan")
    sigma_longitud = float(sigma_largo_m) if _es_finito(sigma_largo_m) else float("nan")
    if _punto_valido(p1) and _punto_valido(p2):
        p1 = (float(p1[0]), float(p1[1]))
        p2 = (float(p2[0]), float(p2[1]))
        distancia_px = float(math.hypot(p2[0] - p1[0], p2[1] - p1[1]))
    if _es_finito(sigma_punto_px) and float(sigma_punto_px) > 0:
        sigma_distancia_px = math.sqrt(2) * float(sigma_punto_px)

    valor = (distancia_px / longitud
             if _es_finito(distancia_px) and _es_finito(longitud) and longitud > 0
             else float("nan"))
    sigma = (valor * math.hypot(sigma_distancia_px / distancia_px, sigma_longitud / longitud)
             if _es_finito(valor) and _es_finito(distancia_px) and distancia_px > 0
             and _es_finito(sigma_distancia_px) and _es_finito(sigma_longitud)
             else float("nan"))

    validacion = validar_calibracion(
        p1=p1, p2=p2, largo_m=largo_m, sigma_largo_m=sigma_largo_m,
        sigma_punto_px=sigma_punto_px, valor=valor, sigma=sigma,
        ancho_px=ancho_px, alto_px=alto_px,
        confirmar_advertencias=confirmar_advertencias,
    )
    if validacion["errores"]:
        raise ValueError("; ".join(validacion["errores"]))

    metadatos = {
        "metodo": "dos clics sobre una regla",
        "origen": origen,
        "formula": "s = distancia_px / longitud_m",
        "p1": [float(p1[0]), float(p1[1])] if _punto_valido(p1) else None,
        "p2": [float(p2[0]), float(p2[1])] if _punto_valido(p2) else None,
        "distancia_px": distancia_px if _es_finito(distancia_px) else None,
        "longitud_m": float(largo_m) if _es_finito(largo_m) else None,
        "sigma_longitud_m": float(sigma_largo_m) if _es_finito(sigma_largo_m) else None,
        "sigma_punto_px": float(sigma_punto_px) if _es_finito(sigma_punto_px) else None,
        "sigma_distancia_px": sigma_distancia_px if _es_finito(sigma_distancia_px) else None,
        "escala_referencia": comparar_escala_referencia(
            valor, sigma, escala_referencia, sigma_referencia
        ) if escala_referencia is not None else None,
        "validacion": validacion,
        "dato_del_usuario": True,
        "valor_predeterminado_usado": False,
    }
    return EscalaCalibracion(valor, sigma, metadatos)


def escala_desde_valor(valor, sigma, origen="--px-por-m", ancho_px=None,
                       alto_px=None, confirmar_advertencias=False,
                       escala_referencia=None, sigma_referencia=None):
    """Registra una escala informada por el usuario sin reemplazarla por otra."""
    validacion = validar_calibracion(
        valor=valor, sigma=sigma, ancho_px=ancho_px, alto_px=alto_px,
        confirmar_advertencias=confirmar_advertencias,
    )
    if validacion["errores"]:
        raise ValueError("; ".join(validacion["errores"]))
    metadatos = {
        "metodo": "escala informada por el usuario",
        "origen": origen,
        "formula": "s informada directamente en px/m",
        "p1": None,
        "p2": None,
        "distancia_px": None,
        "longitud_m": None,
        "sigma_longitud_m": None,
        "sigma_punto_px": None,
        "sigma_distancia_px": None,
        "escala_referencia": comparar_escala_referencia(
            valor, sigma, escala_referencia, sigma_referencia
        ) if escala_referencia is not None else None,
        "validacion": validacion,
        "dato_del_usuario": True,
        "valor_predeterminado_usado": False,
    }
    return EscalaCalibracion(valor, sigma, metadatos)


def escala_desde_etiquetas(p1, p2, datos_etiquetas, sigma_punto_px=1.0,
                           ancho_px=None, alto_px=None,
                           confirmar_advertencias=False,
                           origen="regla marcada con clics",
                           escala_referencia=None, sigma_referencia=None):
    """Escala a partir de dos etiquetas de la regla, con trazabilidad completa.

    Reutiliza escala_px_por_m para el cálculo y la validación, y anota en los
    metadatos las etiquetas, la diferencia, el método de incerteza y m/px.
    """
    longitud_m = datos_etiquetas["longitud_m"]
    sigma_longitud_m = datos_etiquetas["sigma_longitud_m"]
    escala = escala_px_por_m(
        p1, p2, longitud_m, sigma_largo_m=sigma_longitud_m,
        sigma_punto_px=sigma_punto_px, ancho_px=ancho_px, alto_px=alto_px,
        confirmar_advertencias=confirmar_advertencias, origen=origen,
        escala_referencia=escala_referencia, sigma_referencia=sigma_referencia,
    )
    escala.metadatos["etiquetas"] = dict(datos_etiquetas)
    valor, sigma = escala[0], escala[1]
    if valor > 0:
        escala.metadatos["m_por_px"] = 1.0 / valor
        escala.metadatos["sigma_m_por_px"] = sigma / (valor * valor)
    aviso = efecto_marcas_proximas(escala.metadatos.get("distancia_px"), sigma_punto_px)
    if aviso:
        escala.metadatos["advertencias_etiquetas"] = [aviso]
    return escala


def fps_real_con_led(video, roi=None, f_led_hz=None):
    """fps real filmando un LED que parpadea a f_led_hz. Devuelve (fps, incerteza)."""
    if not f_led_hz:
        raise RuntimeError("falta la frecuencia del LED (f_led_hz)")
    cap = cv2.VideoCapture(video)
    brillo = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        brillo.append(frame.mean() if roi is None else
                      frame[roi[1]:roi[1] + roi[3], roi[0]:roi[0] + roi[2]].mean())
    cap.release()
    b = np.array(brillo)
    picos, _ = find_peaks(b, distance=2, prominence=0.3 * (b.max() - b.min()))
    if len(picos) < 4:
        raise RuntimeError("Muy pocos picos detectados: revisar ROI o frecuencia del LED")
    periodos = np.diff(picos)
    n = len(periodos)
    if periodos.std(ddof=1) > 1.0:
        raise RuntimeError(
            f"los {n} periodos entre parpadeos no son constantes (desvío {periodos.std(ddof=1):.2f} "
            f"cuadros): el video no parece un LED parpadeando a {f_led_hz} Hz")
    fps = f_led_hz * periodos.mean()
    sigma_disp = f_led_hz * periodos.std(ddof=1) / np.sqrt(n)
    sigma_cuant = f_led_hz / np.sqrt(12 * n)
    sigma = float(np.hypot(sigma_disp, sigma_cuant))
    return fps, sigma


def a_metros(csv_entrada, csv_salida, px_por_m, sigma_px_por_m=None,
             x0_px=None, y0_px=None, fps_real=None):
    """Convierte px a m; σ de escala se propaga después como sistemática común."""
    d = np.genfromtxt(csv_entrada, delimiter=",", names=True)
    t, x, y, sx, sy = d["t_s"], d["x_px"], d["y_px"], d["sx_px"], d["sy_px"]
    x0 = np.nanmean(x) if x0_px is None else x0_px
    y0 = np.nanmean(y) if y0_px is None else y0_px
    s = float(px_por_m)
    xm, ym = (x - x0) / s, -(y - y0) / s
    sxm, sym = sx / s, sy / s
    if fps_real is not None:
        cap = cv2.VideoCapture(csv_entrada.replace(".csv", ".mp4"))
        fps_decl = cap.get(cv2.CAP_PROP_FPS)
        cap.release()
        t = t * fps_decl / fps_real
    with open(csv_salida, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["t_s", "x_m", "y_m", "sx_m", "sy_m"])
        wr.writerows(zip(t, xm, ym, sxm, sym))
    return t, xm, ym, sxm, sym


if __name__ == "__main__":
    t, x, y, sx, sy = a_metros("tabla.csv", "tabla_m.csv", px_por_m=2000)
    print(f"Amplitud ≈ {np.nanmax(np.abs(x)):.4f} m (real: 0.0500 m)")
