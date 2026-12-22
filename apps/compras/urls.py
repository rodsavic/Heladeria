from django.urls import path

from .views import compraAnularView, compraCreateView, compraDetalleView, comprasReadView

app_name = 'compras'

urlpatterns = [
    path('', comprasReadView, name='compras'),
    path('crear/', compraCreateView, name='crear_compra'),
    path('<int:id_compra>/', compraDetalleView, name='detalle'),
    path('<int:id_compra>/anular/', compraAnularView, name='anular_compra'),
]
