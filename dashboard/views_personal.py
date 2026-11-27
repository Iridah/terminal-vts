# views_personal.py — Sección VII de views.py
from datetime import date
from django.views.decorators.http import require_POST
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import Colaborador, ProvisionDespido
from .provision import calcular_provision, resumen_empresa
from decimal import Decimal, InvalidOperation
from .sargerite import sargerite_shield
from .akama import AkamaStrategy
from .eremita_engine import EremitaEngine
from .oraculo import OraculoSargerite

@login_required
@sargerite_shield(permiso_requerido='puede_ver_dikbig')
def importar_personal(request):
    if request.method == 'POST' and request.FILES.get('archivo_csv'):
        archivo = request.FILES['archivo_csv']
        resultado = AkamaStrategy.ejecucion_fila_a_fila(archivo)
        if 'HTTP_HX_REQUEST' in request.META:
            return render(request, 'dashboard/partials/resultado_importacion.html', {'res': resultado})
        messages.success(request, f"🛡️ Procesados: {resultado['creados']} nuevos, {resultado['actualizados']} actualizados.")
        return redirect('importar_personal')
    return render(request, 'dashboard/importar_personal.html')

@login_required
@sargerite_shield(permiso_requerido='puede_ver_dikbig')
def ficha_personal(request, rut=None):
    colaborador = None
    if rut:
        rut_clean = AkamaStrategy.normalizar_rut(rut)
        colaborador = get_object_or_404(Colaborador, rut=rut_clean)
    return render(request, 'dashboard/ficha_personal.html', {'paciente': colaborador})

@login_required
@sargerite_shield(permiso_requerido='puede_ver_dikbig')
def guardar_ficha(request, rut):
    if request.method == 'POST':
        rut_clean = AkamaStrategy.normalizar_rut(rut)
        paciente = get_object_or_404(Colaborador, rut=rut_clean)
        try:
            paciente.cargo = request.POST.get('cargo')
            paciente.sueldo_base = AkamaStrategy.limpiar_monto(request.POST.get('sueldo', '0'))
            paciente.afp = request.POST.get('afp')
            paciente.sistema_salud = request.POST.get('sistema_salud')
            plan_raw = request.POST.get('plan_isapre_uf', '0').replace(',', '.')
            paciente.plan_isapre_uf = float(plan_raw)
            paciente.tipo_contrato = request.POST.get('tipo_contrato', 'INDEFINIDO')
            paciente.asignacion_movilizacion = AkamaStrategy.limpiar_monto(request.POST.get('movilizacion', '0'))
            paciente.asignacion_colacion = AkamaStrategy.limpiar_monto(request.POST.get('colacion', '0'))
            paciente.direccion = request.POST.get('direccion')
            paciente.comuna = request.POST.get('comuna')
            paciente.telefono = request.POST.get('telefono')
            paciente.correo_electronico = request.POST.get('correo')
            paciente.fecha_inicio = AkamaStrategy.parsear_fecha(request.POST.get('inicio'))
            paciente.fecha_termino = AkamaStrategy.parsear_fecha(request.POST.get('termino'))
            paciente.save()
            return HttpResponse('<div class="alert alert-success animate__animated animate__headShake">🛡️ Expediente sincronizado correctamente.</div>')
        except Exception as e:
            return HttpResponse(f'<div class="alert alert-danger">❌ Error: {str(e)}</div>', status=500)
    return HttpResponse("Método no permitido", status=405)

@login_required
@sargerite_shield(permiso_requerido='puede_ver_dikbig')
def buscar_colaborador(request):
    rut_raw = request.GET.get('rut', '').strip()
    rut_clean = AkamaStrategy.normalizar_rut(rut_raw)
    try:
        colaborador = Colaborador.objects.get(rut=rut_clean)
        return render(request, 'dashboard/partials/_ficha_parcial.html', {'paciente': colaborador})
    except Colaborador.DoesNotExist:
        return HttpResponse('<div class="alert alert-warning">⚠️ No se encontró registro para el RUT: ' + rut_clean + '</div>')

@login_required
@sargerite_shield(permiso_requerido='puede_ver_dikbig')
def vista_mortaja(request, rut):
    colaborador = get_object_or_404(Colaborador, rut=AkamaStrategy.normalizar_rut(rut))
    if not colaborador.fecha_inicio:
        return HttpResponse('<div class="alert alert-warning">⚠️ Falta la fecha de inicio del colaborador.</div>')
    cfg = ProvisionDespido.actual()
    ind = OraculoSargerite.obtener_indicadores()
    p = calcular_provision(colaborador, ind['uf'], cfg)
    context = {
        'colaborador': colaborador,
        'anios': p['meses'] // 12,
        'meses': p['meses'] % 12,
        'sueldo_base': p['base'],
        'provision_anios': p['indemnizacion'] + p['aviso'],
        'vacaciones_monto': p['vacaciones'],
        'total_reserva': p['total'],
    }
    return render(request, 'dashboard/mortaja_modal.html', context)


@login_required
@sargerite_shield(permiso_requerido='puede_ver_dikbig')
def panel_mortaja(request):
    """Pestaña de previsión de despido: pasivo por trabajador y cobertura del depósito."""
    cfg = ProvisionDespido.actual()
    if request.method == 'POST':
        try:
            dep = request.POST.get('deposito', '').strip()
            if dep != '':
                cfg.deposito_monto = AkamaStrategy.limpiar_monto(dep)
                cfg.deposito_fecha = date.today()
            uf = request.POST.get('uf_manual', '').strip()
            if uf != '':
                cfg.uf_manual = Decimal(uf.replace('.', '').replace(',', '.'))
                cfg.uf_manual_fecha = date.today()
            cfg.save()
            messages.success(request, 'Previsión actualizada.')
        except (InvalidOperation, ValueError):
            messages.error(request, 'Valor inválido: revisa el depósito o la UF.')
        return redirect('panel_mortaja')

    ind = OraculoSargerite.obtener_indicadores()
    filas = []
    for c in Colaborador.objects.all().order_by('apellido_paterno'):
        if not c.fecha_inicio:
            continue
        p = calcular_provision(c, ind['uf'], cfg)
        p['colaborador'] = c
        filas.append(p)
    return render(request, 'dashboard/panel_mortaja.html', {
        'filas': filas, 'cfg': cfg, 'uf': ind['uf'], 'uf_fuente': ind.get('uf_fuente'),
        'resumen': resumen_empresa(filas, cfg),
    })


@login_required
def vista_sabana_digital(request):
    colaboradores = Colaborador.objects.all()
    df = EremitaEngine.procesar_sabana_completa(colaboradores)
    sabana_records = df.to_dict('records') if not df.empty else []
    ind = OraculoSargerite.obtener_indicadores()
    context = {
        'sabana': sabana_records,
        'uf_actual': ind['uf'],
        'utm_actual': ind['utm']
    }
    return render(request, 'dashboard/sabana_digital.html', context)

@require_POST
@login_required
def actualizar_indicadores_view(request):
    ind = OraculoSargerite.obtener_indicadores()
    if 'HTTP_HX_REQUEST' in request.META:
        return HttpResponse(f"""
            <i class="fas fa-microchip"></i>
            Estado del Oráculo: <strong>UF: ${ind['uf']} | UTM: ${ind['utm']}</strong>
        """)
    return redirect('sabana_digital')

@login_required
@sargerite_shield(permiso_requerido='puede_ver_dikbig')
def generar_liquidacion_view(request, rut):
    rut_clean = AkamaStrategy.normalizar_rut(rut)
    colaborador = get_object_or_404(Colaborador, rut=rut_clean)
    ind = OraculoSargerite.obtener_indicadores()
    valor_uf = ind['uf']
    resultados = EremitaEngine.calcular_liquidacion(colaborador, valor_uf)
    context = {
        'colaborador': colaborador,
        'res': resultados,
        'uf_dia': valor_uf,
        'fecha_emision': date.today(),
    }
    return render(request, 'dashboard/liquidacion_detalle.html', context)
