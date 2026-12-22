from django.urls import path

from .models import MovimientoCaja
from .views import abrirCajaView, cajaDetalleView, cajaView, cerrarCajaView, movimientoCreateView

app_name = 'caja'

urlpatterns = [
    path('', cajaView, name='caja'),
    path('abrir/', abrirCajaView, name='abrir'),
    path('ingreso/', movimientoCreateView, {'tipo': MovimientoCaja.TIPO_INGRESO}, name='ingreso'),
    path('egreso/', movimientoCreateView, {'tipo': MovimientoCaja.TIPO_EGRESO}, name='egreso'),
    path('cerrar/', cerrarCajaView, name='cerrar'),
    path('<int:id_caja>/', cajaDetalleView, name='detalle'),
]
