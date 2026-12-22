from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.envio_unico import envio_unico
from apps.montos import monto_editable
from apps.usuarios.acceso import permiso_o_admin, tiene_permiso

from .forms import AbrirCajaForm, CerrarCajaForm, MovimientoForm
from .models import Caja, MovimientoCaja


def _sin_caja(request):
    messages.error(request, 'No hay una caja abierta.')
    return redirect('caja:caja')


@login_required(login_url='/')
@permiso_o_admin('caja.view_caja')
def cajaView(request):
    cajas = Caja.objects.select_related('usuario').prefetch_related('movimientos').order_by('-fecha_apertura')
    context = {
        'caja': Caja.actual(),
        'items_page': Paginator(cajas, 10).get_page(request.GET.get('page')),
        'puede_abrir': tiene_permiso(request.user, 'caja.add_caja'),
        'puede_mover': tiene_permiso(request.user, 'caja.add_movimientocaja'),
        'puede_cerrar': tiene_permiso(request.user, 'caja.change_caja'),
    }
    return render(request, 'caja/caja.html', context)


@login_required(login_url='/')
@permiso_o_admin('caja.view_caja')
def cajaDetalleView(request, id_caja):
    caja = get_object_or_404(Caja.objects.select_related('usuario'), pk=id_caja)
    return render(request, 'caja/detalle_caja.html', {'caja': caja})


@login_required(login_url='/')
@permiso_o_admin('caja.add_caja')
@envio_unico('caja:caja')
def abrirCajaView(request):
    if Caja.actual():
        messages.error(request, 'Ya existe una caja abierta. Cerrala antes de abrir otra.')
        return redirect('caja:caja')

    form = AbrirCajaForm(request.POST or None, initial={'saldo_inicial': '0'})
    if request.method == 'POST' and form.is_valid():
        Caja.objects.create(
            saldo_inicial=form.cleaned_data['saldo_inicial'],
            observaciones=form.cleaned_data['observaciones'] or None,
            usuario=request.user,
        )
        messages.success(request, 'Caja abierta.')
        return redirect('caja:caja')
    return render(request, 'caja/form_caja.html', {'form': form, 'titulo': 'Abrir caja', 'boton': 'Abrir caja'})


@login_required(login_url='/')
@permiso_o_admin('caja.add_movimientocaja')
@envio_unico('caja:caja')
def movimientoCreateView(request, tipo):
    form = MovimientoForm(request.POST or None)
    nombre = dict(MovimientoCaja.TIPOS)[tipo].lower()
    with transaction.atomic():
        # Se bloquea la caja para que no se cierre mientras se guarda el movimiento.
        caja = Caja.objects.select_for_update().filter(estado=Caja.ESTADO_ABIERTA).order_by('-fecha_apertura').first()
        if caja is None:
            return _sin_caja(request)
        if request.method == 'POST' and form.is_valid():
            caja.movimientos.create(tipo=tipo, usuario=request.user, **form.cleaned_data)
            messages.success(request, f'Se registró el {nombre}.')
            return redirect('caja:caja')
    return render(request, 'caja/form_caja.html', {'form': form, 'titulo': f'Registrar {nombre}', 'boton': 'Guardar'})


@login_required(login_url='/')
@permiso_o_admin('caja.change_caja')
@envio_unico('caja:caja')
def cerrarCajaView(request):
    with transaction.atomic():
        caja = Caja.objects.select_for_update().filter(estado=Caja.ESTADO_ABIERTA).order_by('-fecha_apertura').first()
        if caja is None:
            return _sin_caja(request)
        saldo_teorico = caja.saldo_teorico()
        form = CerrarCajaForm(request.POST or None, initial={'saldo_cierre': monto_editable(max(saldo_teorico, 0))})
        if request.method == 'POST' and form.is_valid():
            caja.saldo_cierre = form.cleaned_data['saldo_cierre']
            caja.estado = Caja.ESTADO_CERRADA
            caja.fecha_cierre = timezone.now()
            caja.save(update_fields=['saldo_cierre', 'estado', 'fecha_cierre'])
            messages.success(request, 'Caja cerrada.')
            return redirect('caja:detalle', id_caja=caja.pk)
    context = {
        'form': form, 'titulo': 'Cerrar caja', 'boton': 'Cerrar caja', 'saldo_teorico': saldo_teorico,
        'confirmar': '¿Cerrar la caja? Después no se puede volver a abrir.',
    }
    return render(request, 'caja/form_caja.html', context)
