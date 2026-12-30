from django.db import models

from django.utils import timezone
from apps.clientes.models import Cliente
from apps.productos.models import Producto
from apps.tipo_pago.models import TipoPago

class TipoVenta(models.Model):
    id= models.BigAutoField(primary_key=True)
    nombre = models.CharField(db_column='nombre', max_length=50)

    class Meta:
        db_table = 'tipo_venta'
        verbose_name = 'Tipo de Venta'
        verbose_name_plural = 'Tipos de Ventas'

    def __str__(self):
        return super().__str__()


class Venta(models.Model):
    id_venta = models.BigAutoField(primary_key=True)
    fecha_venta = models.DateTimeField(db_column='fecha_venta', default=timezone.now)
    total_iva_10 = models.FloatField(db_column='total_iva_10', null=False)
    total_iva_5 = models.FloatField(db_column='total_iva_5', null=False)
    total_venta = models.FloatField(db_column='total_venta', null=False)
    usuario_creacion = models.BigIntegerField(db_column='usuario_creacion', null=False)
    id_cliente = models.ForeignKey(Cliente, models.DO_NOTHING, db_column='id_cliente', null=False)
    id_tipo_venta = models.ForeignKey(TipoVenta, models.DO_NOTHING, db_column='id_tipo_venta', null=True, blank=True)
    # Texto libre que se imprime en el KuDE (ej. garantias de un alquiler).
    observacion = models.TextField(db_column='observacion', blank=True, default='')

    class Meta:
        db_table = 'ventas'
        verbose_name = 'Venta'
        verbose_name_plural = 'Ventas'

    def __str__(self):
        return f"Venta {self.id_venta} - {self.fecha_venta}"
    

class VentaDetalle(models.Model):
    id_detalle = models.BigAutoField(primary_key=True)
    total_detalle = models.FloatField(db_column='total_detalle', null=False)
    cantidad_producto = models.FloatField(db_column='cantidad_producto', null=False)
    id_venta = models.ForeignKey(Venta, models.DO_NOTHING, db_column='id_venta')
    id_producto = models.ForeignKey(Producto, models.DO_NOTHING, db_column='id_producto')
    total_iva_10 = models.FloatField(db_column='total_iva_10', null=False, default=0.0)
    total_iva_5 = models.FloatField(db_column='total_iva_5', null=False, default=0.0)
    # Opcionales: si vienen cargados reemplazan al nombre y al IVA del producto
    # en la factura (lineas de alquiler con descripcion propia).
    descripcion = models.CharField(db_column='descripcion', max_length=120, blank=True, default='')
    observacion = models.TextField(db_column='observacion', blank=True, default='')
    iva = models.PositiveSmallIntegerField(db_column='iva', null=True, blank=True)

    class Meta:
        db_table = 'venta_detalle'
        verbose_name = 'Venta Detalle'
        verbose_name_plural = 'Ventas Detalles'

    @property
    def descripcion_mostrar(self):
        return self.descripcion or self.id_producto.nombre

    def __str__(self):
        return f"Detalle {self.id_detalle} - Venta {self.id_venta} - Producto {self.id_producto}"
    
class VentaTipoDePago(models.Model):
    id_venta_tipo_pago = models.BigAutoField(primary_key=True)
    id_venta = models.ForeignKey(Venta, models.DO_NOTHING, db_column='id_venta')
    id_tipo_pago = models.ForeignKey(TipoPago, models.DO_NOTHING, db_column='id_tipo_pago')
    monto = models.IntegerField(db_column='monto', null=False)

    class Meta:
        db_table = 'ventas_tipo_de_pago'
        verbose_name = 'Venta Tipo de Pago'
        verbose_name_plural = 'Ventas Tipos de Pago'

    def __str__(self):
        return super().__str__()


# Las ventas generadas por los contratos de alquiler se gestionan (y facturan)
# desde Alquileres > Facturar: no forman parte del listado de ventas ni de los
# totales del dashboard.
SIN_ALQUILERES = {'factura_alquiler__isnull': True}


class VentaSincronizada(models.Model):
    """Codigo unico de cada venta enviada por la app de escritorio. Si la conexion
    se corta justo al guardar, el escritorio la reenvia con el mismo codigo y no
    se registra dos veces. id_venta no es ForeignKey a proposito: una venta que se
    elimina desde la web no debe poder volver a cargarse desde el escritorio."""
    codigo = models.CharField(max_length=36, primary_key=True)
    id_venta = models.BigIntegerField(db_column='id_venta')
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ventas_sincronizadas'
        verbose_name = 'Venta sincronizada'
        verbose_name_plural = 'Ventas sincronizadas'
