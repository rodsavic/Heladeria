import math

from django.db import transaction

from apps.productos.models import Producto

from .models import Compra, CompraDetalle


def _porcentaje_iva(producto):
    try:
        return float(producto.id_iva.descripcion.replace('%', '').strip())
    except ValueError:
        return 0


def iva_incluido(total, porcentaje):
    """IVA contenido en un total con IVA incluido (total/11 y total/21), redondeado al guarani."""
    divisor = {10: 11, 5: 21}.get(porcentaje)
    return math.floor(total / divisor + 0.5) if divisor else 0


@transaction.atomic
def registrar_compra(proveedor, nro_comprobante, detalles, usuario):
    """Mismas reglas que CompraService del escritorio: no modifica el stock y completa
    el costo del producto solo si no tenia. detalles: dicts con producto, cantidad y total."""
    ids = {d['producto'].pk for d in detalles}
    productos = {
        p.pk: p for p in Producto.objects.select_for_update(of=('self',)).select_related('id_iva').filter(pk__in=ids)
    }
    iva = {10: 0, 5: 0}
    for detalle in detalles:
        producto = productos[detalle['producto'].pk]
        porcentaje = _porcentaje_iva(producto)
        if porcentaje in iva:
            iva[porcentaje] += iva_incluido(detalle['total'], porcentaje)
        if not producto.costo_actual:
            producto.costo_actual = detalle['total'] / max(detalle['cantidad'], 1)
            producto.save(update_fields=['costo_actual'])

    compra = Compra.objects.create(
        id_proveedor=proveedor,
        nro_comprobante=nro_comprobante or None,
        total_iva_10=iva[10],
        total_iva_5=iva[5],
        total_compra=sum(d['total'] for d in detalles),
        usuario_creacion=usuario.pk,
    )
    CompraDetalle.objects.bulk_create(
        CompraDetalle(id_compra=compra, id_producto=d['producto'], cantidad_producto=d['cantidad'], total_detalle=d['total'])
        for d in detalles
    )
    return compra
