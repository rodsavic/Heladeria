from django.db import models
from django.utils import timezone

from apps.productos.models import Producto
from apps.proveedores.models import Proveedor


# Tablas compartidas con la app de escritorio (heladeria-desktop): si se cambia
# una columna hay que actualizar tambien su entidad Java.
class Compra(models.Model):
    ESTADO_REGISTRADA = 'REGISTRADA'
    ESTADO_ANULADA = 'ANULADA'
    ESTADOS = (
        (ESTADO_REGISTRADA, 'Registrada'),
        (ESTADO_ANULADA, 'Anulada'),
    )

    id_compra = models.BigAutoField(primary_key=True)
    id_proveedor = models.ForeignKey(Proveedor, models.PROTECT, db_column='id_proveedor')
    fecha_compra = models.DateTimeField(db_column='fecha_compra', default=timezone.now)
    total_iva_10 = models.FloatField(db_column='total_iva_10', default=0)
    total_iva_5 = models.FloatField(db_column='total_iva_5', default=0)
    total_compra = models.FloatField(db_column='total_compra', default=0)
    nro_comprobante = models.CharField(db_column='nro_comprobante', max_length=30, null=True, blank=True)
    estado = models.CharField(db_column='estado', max_length=15, choices=ESTADOS, default=ESTADO_REGISTRADA)
    usuario_creacion = models.BigIntegerField(db_column='usuario_creacion')

    class Meta:
        db_table = 'compras'
        verbose_name = 'Compra'
        verbose_name_plural = 'Compras'

    def __str__(self):
        return f'Compra {self.id_compra} - {self.fecha_compra}'


class CompraDetalle(models.Model):
    id_detalle = models.BigAutoField(primary_key=True)
    id_compra = models.ForeignKey(Compra, models.CASCADE, db_column='id_compra', related_name='detalles')
    id_producto = models.ForeignKey(Producto, models.PROTECT, db_column='id_producto')
    total_detalle = models.FloatField(db_column='total_detalle')
    cantidad_producto = models.FloatField(db_column='cantidad_producto')

    class Meta:
        db_table = 'compra_detalle'
        verbose_name = 'Detalle de compra'
        verbose_name_plural = 'Detalles de compra'

    def __str__(self):
        return f'Detalle {self.id_detalle} - Compra {self.id_compra_id}'
