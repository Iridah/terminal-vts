# dashboard/provision.py — Previsión de despido ("mortaja"), cálculo puro y testeable.
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

D = Decimal


def _redondear(x):
    return D(x).quantize(D("1"), rounding=ROUND_HALF_UP)


def meses_entre(inicio, hoy):
    """Meses completos transcurridos entre dos fechas."""
    m = (hoy.year - inicio.year) * 12 + hoy.month - inicio.month
    if hoy.day < inicio.day:
        m -= 1
    return max(m, 0)


def anios_indemnizables(inicio, hoy, tope=11):
    """Art. 163: un mes por año de servicio y fracción superior a seis meses, con tope de años."""
    meses = meses_entre(inicio, hoy)
    anios, resto = divmod(meses, 12)
    if resto > 6:
        anios += 1
    return min(anios, tope)


def calcular_provision(colaborador, valor_uf, config, hoy=None, incluir_aviso=True):
    """Pasivo máximo si se despide hoy (necesidades de la empresa, con indemnización sustitutiva).

    Base: sueldo base + movilización + colación (criterio conservador, Art. 172; validar con abogado).
    La base mensual se topa en `tope_indemnizacion_uf` UF para años de servicio y aviso.
    """
    hoy = hoy or date.today()
    uf = D(str(valor_uf))
    base = (D(str(colaborador.sueldo_base))
            + D(str(colaborador.asignacion_movilizacion))
            + D(str(colaborador.asignacion_colacion)))
    tope_pesos = D(str(config.tope_indemnizacion_uf)) * uf
    base_topada = min(base, tope_pesos)

    meses = meses_entre(colaborador.fecha_inicio, hoy)
    anios = anios_indemnizables(colaborador.fecha_inicio, hoy, config.tope_anios)
    indemnizacion = _redondear(base_topada * anios)
    aviso = _redondear(base_topada) if incluir_aviso else D(0)

    # Feriado proporcional: 1,25 días hábiles por mes, menos los ya tomados; valor día = base/30.
    dias = max(D(meses) * D("1.25") - D(str(colaborador.dias_vacaciones_tomados)), D(0))
    vacaciones = _redondear(dias * base / D(30))

    total = indemnizacion + aviso + vacaciones
    return {
        'base': _redondear(base),
        'base_topada': _redondear(base_topada),
        'tope_aplicado': base > tope_pesos,
        'meses': meses,
        'anios_servicio': meses // 12,
        'anios_indemnizables': anios,
        'indemnizacion': indemnizacion,
        'aviso': aviso,
        'dias_vacaciones': dias.quantize(D("0.01")),
        'vacaciones': vacaciones,
        'total': total,
    }


def resumen_empresa(filas, config):
    """filas: lista de dicts de calcular_provision. Devuelve totales y cobertura."""
    pasivo = sum((f['total'] for f in filas), D(0))
    requerido = _redondear(pasivo * D(str(config.ratio_cobertura)))
    deposito = D(str(config.deposito_monto))
    cobertura = (deposito / pasivo * 100).quantize(D("0.1")) if pasivo > 0 else None
    meta = D(str(config.ratio_cobertura)) * 100
    if cobertura is None:
        estado = 'sin-pasivo'
    elif cobertura >= meta:
        estado = 'ok'
    elif cobertura >= 100:
        estado = 'justo'
    else:
        estado = 'bajo'
    return {
        'pasivo': pasivo, 'requerido': requerido, 'deposito': deposito,
        'cobertura': cobertura, 'meta': meta.quantize(D("1")),
        'diferencia': requerido - deposito, 'estado': estado,
    }
