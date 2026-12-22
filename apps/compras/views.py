from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.envio_unico import envio_unico
from apps.proveedores.models import Proveedor
from apps.usuarios.acceso import permiso_o_admin, tiene_permiso

from .forms import CompraForm, DetalleFormSet
from .models import Compra
from .services import registrar_compra


@login_required(login_url='/')
@permiso_o_admin('compras.view_compra')
def comprasReadView(request):
    compras = Compra.objects.select_related('id_proveedor').order_by('-fecha_compra')
    context = {
        'items_page': Paginator(compras, 10).get_page(request.GET.get('page')),
        'puede_crear': tiene_permiso(request.user, 'compras.add_compra'),
        'puede_anular': tiene_permiso(request.user, 'compras.change_compra'),
    }
    return render(request, 'compras/compras.html', context)


@login_required(login_url='/')
@permiso_o_admin('compras.view_compra')
def compraDetalleView(request, id_compra):
    compra = get_object_or_404(Compra.objects.select_related('id_proveedor'), pk=id_compra)
    context = {'compra': compra, 'detalles': compra.detalles.select_related('id_producto').order_by('pk')}
    return render(request, 'compras/detalle_compra.html', context)


@login_required(login_url='/')
@permiso_o_admin('compras.add_compra')
@envio_unico('compras:compras')
def compraCreateView(request):
    if not Proveedor.objects.exists():
        messages.error(request, 'Primero registrá al menos un proveedor.')
        return redirect('compras:compras')

    form = CompraForm(request.POST or None)
    detalles = DetalleFormSet(request.POST or None, prefix='detalle')
    if request.method == 'POST':
        if form.is_valid() and detalles.is_valid():
            registrar_compra(
                form.cleaned_data['proveedor'], form.cleaned_data['nro_comprobante'],
                [f.cleaned_data for f in detalles if f.has_changed()], request.user,
            )
            messages.success(request, 'Compra registrada. El stock no cambia: actualizalo en Productos.')
            return redirect('compras:compras')
        messages.error(request, 'Revisá los campos marcados en el formulario.')
    return render(request, 'compras/crear_compra.html', {'form': form, 'detalles': detalles})


@login_required(login_url='/')
@permiso_o_admin('compras.change_compra')
@require_POST
def compraAnularView(request, id_compra):
    get_object_or_404(Compra, pk=id_compra)
    anuladas = Compra.objects.filter(pk=id_compra, estado=Compra.ESTADO_REGISTRADA).update(estado=Compra.ESTADO_ANULADA)
    if anuladas:
        messages.success(request, 'Compra anulada.')
    else:
        messages.info(request, 'La compra ya estaba anulada.')
    return redirect('compras:compras')
