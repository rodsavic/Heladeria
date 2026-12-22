from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('home/', include("apps.home.urls")),
    path('', include("apps.authentication.urls")),
    path("usuarios/", include("apps.usuarios.urls")),
    path("clientes/", include("apps.clientes.urls")),
    path("productos/", include("apps.productos.urls")),
    path("proveedores/", include("apps.proveedores.urls")),
    path("gastos/", include("apps.gastos.urls")),
    path("caja/", include("apps.caja.urls")),
    path("compras/", include("apps.compras.urls")),
    path("alquileres/", include("apps.alquileres.urls")),
    path("ventas/", include("apps.ventas.urls")),
    path("factura/", include("apps.factura.urls")),
    path("dashboard/", include("apps.dashboard.urls")),
    path("inventario/", include("apps.inventario.urls")),
    path("configuracion/", include("apps.configuracion.urls")),
    path("catalogos/", include("apps.catalogos.urls")),
]

