from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.ventas.models import VentaTipoDePago

ID_TIPO_PAGO_EFECTIVO = 1


# Tablas compartidas con la app de escritorio (heladeria-desktop): si se cambia
# una columna hay que actualizar tambien su entidad Java.
class Caja(models.Model):
    ESTADO_ABIERTA = 'ABIERTA'
    ESTADO_CERRADA = 'CERRADA'
    ESTADOS = (
        (ESTADO_ABIERTA, 'Abierta'),
        (ESTADO_CERRADA, 'Cerrada'),
    )

    id_caja = models.BigAutoField(primary_key=True)
    fecha_apertura = models.DateTimeField(db_column='fecha_apertura', default=timezone.now)
    saldo_inicial = models.FloatField(db_column='saldo_inicial', default=0)
    fecha_cierre = models.DateTimeField(db_column='fecha_cierre', null=True, blank=True)
    # Efectivo contado al cerrar.
    saldo_cierre = models.FloatField(db_column='saldo_cierre', null=True, blank=True)
    estado = models.CharField(db_column='estado', max_length=10, choices=ESTADOS, default=ESTADO_ABIERTA)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, db_column='usuario_id', related_name='cajas')
    observaciones = models.CharField(db_column='observaciones', max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'caja'
        verbose_name = 'Caja'
        verbose_name_plural = 'Cajas'

    def __str__(self):
        return f'Caja {self.id_caja} - {self.estado}'

    @property
    def abierta(self):
        return self.estado == self.ESTADO_ABIERTA

    @classmethod
    def actual(cls):
        return cls.objects.filter(estado=cls.ESTADO_ABIERTA).order_by('-fecha_apertura').first()

    # Los tres calculos siguen a CajaService / CajaRepository del escritorio.
    def ventas_en_efectivo(self):
        """Cobros en efectivo (web y escritorio) entre la apertura y el cierre, sin alquileres."""
        return VentaTipoDePago.objects.filter(
            id_tipo_pago=ID_TIPO_PAGO_EFECTIVO,
            id_venta__fecha_venta__range=(self.fecha_apertura, self.fecha_cierre or timezone.now()),
            id_venta__factura_alquiler__isnull=True,
        ).aggregate(total=models.Sum('monto'))['total'] or 0

    def saldo_teorico(self):
        """Efectivo que deberia haber: saldo inicial + movimientos + ventas en efectivo."""
        movimientos = sum(
            m.monto if m.tipo == MovimientoCaja.TIPO_INGRESO else -m.monto for m in self.movimientos.all()
        )
        return self.saldo_inicial + movimientos + self.ventas_en_efectivo()

    def diferencia(self):
        """Efectivo contado menos el teorico. None mientras este abierta."""
        return None if self.saldo_cierre is None else self.saldo_cierre - self.saldo_teorico()


class MovimientoCaja(models.Model):
    TIPO_INGRESO = 'INGRESO'
    TIPO_EGRESO = 'EGRESO'
    TIPOS = (
        (TIPO_INGRESO, 'Ingreso'),
        (TIPO_EGRESO, 'Egreso'),
    )

    id_movimiento = models.BigAutoField(primary_key=True)
    id_caja = models.ForeignKey(Caja, models.CASCADE, db_column='id_caja', related_name='movimientos')
    tipo = models.CharField(db_column='tipo', max_length=10, choices=TIPOS)
    monto = models.FloatField(db_column='monto')
    concepto = models.CharField(db_column='concepto', max_length=150)
    fecha = models.DateTimeField(db_column='fecha', default=timezone.now)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, db_column='usuario_id', related_name='movimientos_caja')

    class Meta:
        db_table = 'movimiento_caja'
        verbose_name = 'Movimiento de caja'
        verbose_name_plural = 'Movimientos de caja'

    def __str__(self):
        return f'{self.tipo} {self.monto} - {self.concepto}'
